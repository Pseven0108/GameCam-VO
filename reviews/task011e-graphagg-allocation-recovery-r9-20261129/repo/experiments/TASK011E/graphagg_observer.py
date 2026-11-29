"""Task-local GraphAgg guard with an optional equivalent explicit-size path.

R9 supplies the output size inferred from the validated compact CPU inverse
map to the same frozen scatter_mean. No index, feature, sum or division changes.
The default remains the earlier pass-through observer for regression tests.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import threading
import time
from pathlib import Path


class GraphAggInputGuardError(RuntimeError):
    """Raised before scatter allocation when the GraphAgg inverse map is invalid."""


def _cpu_values(tensor, limit=4096):
    if not hasattr(tensor, "detach"):
        return None, None, None
    cpu = tensor.detach().to(device="cpu").contiguous()
    raw = cpu.numpy().tobytes()
    values = cpu.reshape(-1).tolist() if cpu.numel() <= limit else None
    return hashlib.sha256(raw).hexdigest(), values, cpu


def _jsonable_shape(tensor):
    return [int(x) for x in tensor.shape]


def make_scatter_mean_observer(original, emit, *, max_output_bytes=2 * 1024**3,
                               max_index_items=1_000_000,
                               pin_output_dim_size=False):
    """Wrap scatter_mean with a compact-index invariant check and audit record."""
    def observed(src, index, *args, **kwargs):
        started = time.perf_counter()
        dim = kwargs.get("dim", args[0] if args else -1)
        dim_size = kwargs.get("dim_size", args[2] if len(args) > 2 else None)
        out = kwargs.get("out", args[1] if len(args) > 1 else None)
        detail = {
            "event": "scatter_mean_preflight",
            "source_shape": _jsonable_shape(src) if hasattr(src, "shape") else None,
            "source_dtype": str(getattr(src, "dtype", None)),
            "source_device": str(getattr(src, "device", None)),
            "index_shape": _jsonable_shape(index) if hasattr(index, "shape") else None,
            "index_dtype": str(getattr(index, "dtype", None)),
            "index_device": str(getattr(index, "device", None)),
            "dim": int(dim) if isinstance(dim, int) else str(dim),
            "explicit_dim_size": int(dim_size) if dim_size is not None else None,
            "pin_output_dim_size": bool(pin_output_dim_size),
        }
        violations = []
        try:
            ndim = int(src.ndim)
            normalized_dim = int(dim)
            if normalized_dim < 0:
                normalized_dim += ndim
            if normalized_dim < 0 or normalized_dim >= ndim:
                violations.append("dimension_out_of_range")
                normalized_dim = 1 if ndim > 1 else 0
            detail["normalized_dim"] = normalized_dim
            detail["source_dim_extent"] = int(src.shape[normalized_dim])
            detail["index_numel"] = int(index.numel())
            if str(index.dtype) != 'torch.int64':
                violations.append('inverse_index_not_int64')
            if int(index.ndim) != 1:
                violations.append('inverse_index_not_one_dimensional')
            if int(index.numel()) != int(src.shape[normalized_dim]):
                violations.append('inverse_index_length_mismatch')
            if int(index.numel()) > max_index_items:
                violations.append("index_vector_exceeds_observer_limit")
                raise GraphAggInputGuardError("GraphAgg inverse index exceeds observer limit")

            digest, values, index_cpu = _cpu_values(index, limit=max_index_items)
            flat = index_cpu.reshape(-1).tolist()
            detail["index_sha256"] = digest
            detail["index_values"] = values
            if flat:
                imin, imax = int(min(flat)), int(max(flat))
                unique_count = len(set(flat))
                detail.update(index_min=imin, index_max=imax,
                              index_unique_count=unique_count)
                if imin < 0:
                    violations.append("negative_inverse_index")
                if imax >= int(src.shape[normalized_dim]):
                    violations.append("inverse_index_exceeds_source_extent")
                if imin != 0 or imax + 1 != unique_count:
                    violations.append("inverse_labels_not_dense_zero_based")
                inferred_dim_size = int(dim_size) if dim_size is not None else imax + 1
            else:
                detail.update(index_min=None, index_max=None, index_unique_count=0)
                inferred_dim_size = int(dim_size) if dim_size is not None else 0

            if pin_output_dim_size:
                minimal_dim_size = int(max(flat)) + 1 if flat else 0
                if dim_size is not None and int(dim_size) != minimal_dim_size:
                    violations.append('explicit_size_differs_from_validated_minimal_size')
                if out is not None:
                    violations.append('explicit_size_GraphAgg_path_requires_no_out')
                detail['validated_minimal_dim_size'] = minimal_dim_size
                detail['output_size_source'] = 'CPU_validated_unchanged_inverse_map'

            output_shape = list(src.shape)
            output_shape[normalized_dim] = inferred_dim_size
            output_elements = math.prod(int(x) for x in output_shape)
            output_bytes = output_elements * int(src.element_size())
            detail.update(inferred_output_shape=output_shape,
                          estimated_output_elements=output_elements,
                          estimated_output_bytes=output_bytes)
            if out is not None:
                detail["provided_out_shape"] = _jsonable_shape(out)
            if output_bytes > max_output_bytes:
                violations.append("estimated_output_exceeds_guard_limit")

            detail["preflight"] = "BLOCKED" if violations else "PASS"
            detail["violations"] = violations
            detail["preflight_seconds"] = time.perf_counter() - started
            emit(detail)
            if violations:
                raise GraphAggInputGuardError(
                    "GraphAgg scatter_mean input guard: " + ",".join(violations)
                )
        except GraphAggInputGuardError:
            raise
        except BaseException as error:
            detail.update(preflight="OBSERVER_ERROR", observer_error=repr(error),
                          preflight_seconds=time.perf_counter() - started)
            emit(detail)
            # Do not risk an unbounded allocation if the observer cannot establish
            # the shape contract. The frozen operation is untouched on valid input.
            raise GraphAggInputGuardError(
                "Could not validate GraphAgg scatter_mean allocation safely"
            ) from error

        if not pin_output_dim_size:
            return original(src, index, *args, **kwargs)
        # This only bypasses the library's expanded CUDA index.max() sizing.
        # Use the unchanged original tensors and native scatter_add_/division.
        forwarded_args = list(args)
        forwarded_kwargs = dict(kwargs)
        if len(forwarded_args) > 2:
            forwarded_args[2] = minimal_dim_size
        else:
            forwarded_kwargs['dim_size'] = minimal_dim_size
        result = original(src, index, *forwarded_args, **forwarded_kwargs)
        if list(result.shape) != output_shape or result.dtype != src.dtype or result.device != src.device:
            raise GraphAggInputGuardError('Native scatter output violates validated shape/dtype/device')
        after_digest, _, _ = _cpu_values(index, limit=max_index_items)
        if after_digest != digest:
            raise GraphAggInputGuardError('Inverse map changed during native scatter execution')
        emit(dict(event='scatter_mean_explicit_size_verified',
                  output_shape=list(result.shape),output_dim_size=minimal_dim_size,
                  index_sha256=after_digest,index_unchanged=True,
                  native_scatter_function_unchanged=True))
        return result
    return observed


def install_graphagg_observer(journal_path, *, context=None, pin_output_dim_size=False):
    """Install a pass-through observer on the frozen DROID-W GraphAgg call."""
    import importlib
    module = importlib.import_module("src.modules.droid_net.droid_net")
    if getattr(module, "_task011e_r7_observer", None):
        raise RuntimeError("R7 GraphAgg observer already installed in this process")
    path = Path(journal_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    local = threading.local()
    serial = {"value": 0}

    def emit(event):
        record = dict(event)
        record["timestamp_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
        record["context"] = context or {}
        with lock, path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()

    def summarize_ii(ii):
        digest, values, cpu = _cpu_values(ii)
        flat = cpu.reshape(-1).tolist()
        return {
            "ii_shape": _jsonable_shape(ii),
            "ii_dtype": str(ii.dtype),
            "ii_device": str(ii.device),
            "ii_numel": int(ii.numel()),
            "ii_sha256": digest,
            "ii_values": values,
            "ii_min": int(min(flat)) if flat else None,
            "ii_max": int(max(flat)) if flat else None,
            "ii_unique_count": len(set(flat)),
        }

    original_scatter = module.scatter_mean
    original_forward = module.GraphAgg.forward

    def graphagg_forward(self, net, ii):
        serial["value"] += 1
        call_id = serial["value"]
        previous = getattr(local, "call_id", None)
        local.call_id = call_id
        emit({"event": "graphagg_enter", "call_id": call_id,
              "net_shape": _jsonable_shape(net), "net_dtype": str(net.dtype),
              "net_device": str(net.device), **summarize_ii(ii)})
        try:
            result = original_forward(self, net, ii)
            emit({"event": "graphagg_exit", "call_id": call_id,
                  "status": "PASS"})
            return result
        except BaseException as error:
            emit({"event": "graphagg_exception", "call_id": call_id,
                  "type": type(error).__name__, "error": str(error)})
            raise
        finally:
            local.call_id = previous

    def scatter_emit(event):
        event["call_id"] = getattr(local, "call_id", None)
        emit(event)

    module.scatter_mean = make_scatter_mean_observer(
        original_scatter, scatter_emit,pin_output_dim_size=pin_output_dim_size)
    module.GraphAgg.forward = graphagg_forward
    module._task011e_r7_observer = {
        "original_scatter_mean": original_scatter,
        "original_graphagg_forward": original_forward,
        "journal_path": str(path),
    }
    emit({"event": "observer_installed", "status": "PASS",
          "pin_output_dim_size": bool(pin_output_dim_size)})
    return module._task011e_r7_observer

