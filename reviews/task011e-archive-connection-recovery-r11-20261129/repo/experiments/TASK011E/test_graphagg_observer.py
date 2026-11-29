import tempfile
import unittest
from pathlib import Path

import torch

from graphagg_observer import GraphAggInputGuardError, make_scatter_mean_observer


def fake_scatter_mean(src, index, dim=0, out=None, dim_size=None):
    if dim < 0:
        dim += src.ndim
    size = list(src.shape)
    size[dim] = int(dim_size) if dim_size is not None else (int(index.max()) + 1 if index.numel() else 0)
    result = torch.zeros(size, dtype=src.dtype, device=src.device)
    result.index_add_(dim, index, src)
    counts = torch.zeros(size[dim], dtype=src.dtype, device=src.device)
    if index.numel():
        counts.index_add_(0, index, torch.ones_like(index, dtype=src.dtype))
        shape = [1] * src.ndim
        shape[dim] = size[dim]
        result = result / counts.reshape(shape).clamp_min(1)
    return result


class GraphAggObserverTests(unittest.TestCase):
    def setUp(self):
        self.records = []
        self.observed = make_scatter_mean_observer(fake_scatter_mean, self.records.append,
                                                   max_output_bytes=1024 * 1024)

    def test_valid_compact_indices_match_original_bitwise(self):
        src = torch.arange(1 * 4 * 2 * 2, dtype=torch.float32).reshape(1, 4, 2, 2)
        index = torch.tensor([0, 1, 1, 2], dtype=torch.long)
        expected = fake_scatter_mean(src, index, dim=1)
        actual = self.observed(src, index, dim=1)
        self.assertTrue(torch.equal(actual, expected))
        self.assertEqual(self.records[-1]["preflight"], "PASS")
        self.assertEqual(self.records[-1]["index_values"], [0, 1, 1, 2])

    def test_invalid_huge_inverse_is_blocked_before_original(self):
        src = torch.zeros((1, 4, 2, 2), dtype=torch.float32)
        index = torch.tensor([0, 1, 2, 10_000_000], dtype=torch.long)
        called = {"value": False}
        def forbidden(*args, **kwargs):
            called["value"] = True
            return fake_scatter_mean(*args, **kwargs)
        observer = make_scatter_mean_observer(forbidden, self.records.append)
        with self.assertRaises(GraphAggInputGuardError):
            observer(src, index, dim=1)
        self.assertFalse(called["value"])
        self.assertEqual(self.records[-1]["preflight"], "BLOCKED")
        self.assertIn("inverse_index_exceeds_source_extent", self.records[-1]["violations"])

    def test_negative_inverse_is_blocked(self):
        src = torch.zeros((1, 3, 1), dtype=torch.float32)
        index = torch.tensor([0, -1, 1], dtype=torch.long)
        with self.assertRaises(GraphAggInputGuardError):
            self.observed(src, index, dim=1)
        self.assertIn("negative_inverse_index", self.records[-1]["violations"])

    def test_sparse_non_dense_labels_are_blocked(self):
        src = torch.zeros((1, 4, 1), dtype=torch.float32)
        index = torch.tensor([0, 2, 2, 3], dtype=torch.long)
        with self.assertRaises(GraphAggInputGuardError):
            self.observed(src, index, dim=1)
        self.assertIn("inverse_labels_not_dense_zero_based", self.records[-1]["violations"])

    def test_output_size_guard_is_checked_before_original(self):
        src = torch.zeros((1, 4, 8192), dtype=torch.float32)
        index = torch.tensor([0, 1, 2, 3], dtype=torch.long)
        called = {"value": False}
        def forbidden(*args, **kwargs):
            called["value"] = True
            return fake_scatter_mean(*args, **kwargs)
        observer = make_scatter_mean_observer(forbidden, self.records.append,
                                              max_output_bytes=100)
        with self.assertRaises(GraphAggInputGuardError):
            observer(src, index, dim=1)
        self.assertFalse(called["value"])
        self.assertIn("estimated_output_exceeds_guard_limit", self.records[-1]["violations"])

    def test_same_objects_and_arguments_reach_original(self):
        src = torch.zeros((1, 2, 3), dtype=torch.float32)
        index = torch.tensor([0, 1], dtype=torch.long)
        seen = {}
        def recording_original(actual_src, actual_index, *args, **kwargs):
            seen.update(src=actual_src, index=actual_index, args=args, kwargs=kwargs)
            return fake_scatter_mean(actual_src, actual_index, *args, **kwargs)
        observer = make_scatter_mean_observer(recording_original, self.records.append)
        observer(src, index, 1)
        self.assertIs(seen["src"], src)
        self.assertIs(seen["index"], index)
        self.assertEqual(seen["args"], (1,))
        self.assertEqual(seen["kwargs"], {})

    def test_observer_records_estimated_output_shape_and_bytes(self):
        src = torch.zeros((1, 4, 2, 3), dtype=torch.float64)
        index = torch.tensor([0, 1, 1, 2], dtype=torch.long)
        self.observed(src, index, dim=1)
        record = self.records[-1]
        self.assertEqual(record["inferred_output_shape"], [1, 3, 2, 3])
        self.assertEqual(record["estimated_output_bytes"], 144)


if __name__ == "__main__":
    unittest.main(verbosity=2)
