# R12 archive integrity audit

Local archive root was read-only during this audit. Attempt: `R12_8893bfd600424aac9b70258b3410e860`.

- manifests: 2,026; unique logical paths: 2,026
- segment references: 1,479,501
- full-hashed unique objects: 49,206; object bytes: 19,524,460,244
- manifest-referenced logical bytes: 239,906,896,362
- receipt records: 2,224; unique receipted paths: 2,026
- missing or unreferenced objects: 0; orphan receipt paths: 0
- partial downloads preserved: 6

The verifier checks each object content SHA against its address, expected size, manifest format and contiguous offsets, each full manifest SHA from receipts, and each receipt's attempt/path/size/hash identity. Historical receipts state each archived logical file had passed full-read reconstruction at receive time. This pass did not reconstruct and re-read every logical file end-to-end.
