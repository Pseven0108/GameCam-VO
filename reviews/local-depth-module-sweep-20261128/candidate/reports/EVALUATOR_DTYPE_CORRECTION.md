# Offline evidence-check correction

The first scoring pass stopped before finishing because it compared every double-precision saved audit value against the exact decimal 1e-5. Four JDSA events contain rejected sources, correctly unchanged from native float32 inputs. Their minimum is exactly float32(1e-5) = 9.999999747378752e-6. No accepted proposal is below 1e-5, no rejected value is below the native representable floor, and every rejected source is bitwise unchanged.

The v2 scorer checks accepted logged float64 proposals against 1e-5, rejected native values against the native float32 floor, and rejected before/after arrays for exact equality. Both evaluator versions, the first failure log and partial outputs are preserved. No inference, algorithm, trajectory or parameter was changed or repeated.
