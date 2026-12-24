# Review queue from the original 600 changes

Use this queue to request owner labels. No candidate here is a verified feature. Counts are per repository and change, and the same path can recur. One broad edit can dominate file counts. A link means an edited line overlapped a registry or catalog range. A related match is an additional source candidate in another project.

| Project | Changes | With code | With feature links | Cross-project candidates | Unmapped non-test path occurrences | Of which code |
|---|---:|---:|---:|---:|---:|---:|
| delta | 120 | 100 | 19 | 0 | 684 | 604 |
| gluten | 120 | 90 | 3 | 1 | 3493 | 317 |
| livy | 120 | 72 | 32 | 0 | 472 | 131 |
| spark | 120 | 104 | 37 | 12 | 682 | 446 |
| velox | 120 | 106 | 2 | 2 | 729 | 493 |

## How to improve without contaminating the benchmark

Review the most frequent unmapped production paths below plus a random control sample. The links open the first changed hunk of the most recent unmapped occurrence. Classify as missing contract, missing binding, broad internal utility, unrelated maintenance or unsupported syntax. Record the accepted scope, excluded cases, test IDs and evidence SHA. Require a negative fixture for misleading near-matches.

Use these 600 changes only for development after inspecting the gaps. Measure future changes on a later sealed window or a held-out fork. Compare precision and abstentions as well as recall. Never promote a path solely because it changed often.

## delta

- 13 changes · [spark/v2/src/main/scala/org/apache/spark/sql/delta/v2/read/DeltaV2MicroBatchStream.scala](https://github.com/delta-io/delta/blob/33dc77525b21a55201213df7fbba1b1cddfa2dcb/spark/v2/src/main/scala/org/apache/spark/sql/delta/v2/read/DeltaV2MicroBatchStream.scala#L48)
- 12 changes · [spark/src/main/scala/org/apache/spark/sql/delta/OptimisticTransaction.scala](https://github.com/delta-io/delta/blob/e956349363951bb5d235c0929b25755c61234de7/spark/src/main/scala/org/apache/spark/sql/delta/OptimisticTransaction.scala#L1096)
- 7 changes · [spark/src/main/scala/org/apache/spark/sql/delta/amt/AMTWriteHelper.scala](https://github.com/delta-io/delta/blob/03c17d3aa0740a1e7306b8eea12ed1fdef8f9f46/spark/src/main/scala/org/apache/spark/sql/delta/amt/AMTWriteHelper.scala#L25)
- 6 changes · [spark/src/main/scala/org/apache/spark/sql/delta/amt/AMTWriterManager.scala](https://github.com/delta-io/delta/blob/3a7aeec6ac4deab132b093bbfbb2fe21f2206e8c/spark/src/main/scala/org/apache/spark/sql/delta/amt/AMTWriterManager.scala#L934)
- 6 changes · [spark/src/main/scala/org/apache/spark/sql/delta/sources/DeltaSource.scala](https://github.com/delta-io/delta/blob/33dc77525b21a55201213df7fbba1b1cddfa2dcb/spark/src/main/scala/org/apache/spark/sql/delta/sources/DeltaSource.scala#L22)

## gluten

- 6 changes · [backends-velox/src/main/scala/org/apache/gluten/backendsapi/velox/VeloxSparkPlanExecApi.scala](https://github.com/apache/gluten/blob/b41fdaac2de36d6abeb9fc4bb04d9cb0534a577d/backends-velox/src/main/scala/org/apache/gluten/backendsapi/velox/VeloxSparkPlanExecApi.scala#L85)
- 5 changes · [backends-velox/src/main/scala/org/apache/spark/sql/errors/VeloxNativeErrorTranslator.scala](https://github.com/apache/gluten/blob/0d1674030ae0b9956ef66072e308e4fe4de90c36/backends-velox/src/main/scala/org/apache/spark/sql/errors/VeloxNativeErrorTranslator.scala#L51)
- 5 changes · [cpp/velox/compute/VeloxBackend.cc](https://github.com/apache/gluten/blob/772da121c039483a74937e05a27c5c3c7ad12890/cpp/velox/compute/VeloxBackend.cc#L59)
- 5 changes · [gluten-core/src/main/scala/org/apache/spark/sql/errors/NativeErrorTranslator.scala](https://github.com/apache/gluten/blob/52bb6b31511ce08901895f07f7d03a95c82d63d3/gluten-core/src/main/scala/org/apache/spark/sql/errors/NativeErrorTranslator.scala#L21)
- 4 changes · [backends-velox/src/main/scala/org/apache/gluten/execution/ColumnarPartialProjectExec.scala](https://github.com/apache/gluten/blob/30d36ea55348db4a6b74de3d13dbd6ca76d7a9f7/backends-velox/src/main/scala/org/apache/gluten/execution/ColumnarPartialProjectExec.scala#L38)

## livy

- 11 changes · [server/src/main/scala/org/apache/livy/utils/SparkKubernetesApp.scala](https://github.com/apache/livy/blob/48a143a9e234ef9e6dc2a04e12a71e956a5b9a5c/server/src/main/scala/org/apache/livy/utils/SparkKubernetesApp.scala#L628)
- 8 changes · [python-api/setup.py](https://github.com/apache/livy/blob/e958c4556e8c05616371016a67a12471aca53b09/python-api/setup.py#L27)
- 8 changes · [server/src/main/scala/org/apache/livy/server/LivyServer.scala](https://github.com/apache/livy/blob/d59ebeccac1ef19942532b139b5f85d0d25a7518/server/src/main/scala/org/apache/livy/server/LivyServer.scala#L277)
- 6 changes · [server/src/main/scala/org/apache/livy/sessions/Session.scala](https://github.com/apache/livy/blob/c25df25f4c55e9f175d4df0fc3b810e7437d8fa6/server/src/main/scala/org/apache/livy/sessions/Session.scala#L123)
- 5 changes · [thriftserver/server/src/main/scala/org/apache/livy/thriftserver/LivyThriftSessionManager.scala](https://github.com/apache/livy/blob/acb11e11ebaf36c5792e0b51d90421964c57c88d/thriftserver/server/src/main/scala/org/apache/livy/thriftserver/LivyThriftSessionManager.scala#L77)

## spark

- 7 changes · [sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/analysis/StreamingJoinHelper.scala](https://github.com/apache/spark/blob/da15194f853f60b095a9910d4366cea534696e0e/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/analysis/StreamingJoinHelper.scala#L1289)
- 7 changes · [sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/operators/stateful/join/StreamingSymmetricHashJoinExec.scala](https://github.com/apache/spark/blob/63896e342b937e258294b95b6cfd8f6c3cedb6e9/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/operators/stateful/join/StreamingSymmetricHashJoinExec.scala#L258)
- 6 changes · [sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/optimizer/Optimizer.scala](https://github.com/apache/spark/blob/492f8ffd49878dec4c80cea985ae4fe805ddd3d2/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/optimizer/Optimizer.scala#L145)
- 6 changes · [sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/operators/stateful/join/StreamingSymmetricHashJoinHelper.scala](https://github.com/apache/spark/blob/63896e342b937e258294b95b6cfd8f6c3cedb6e9/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/operators/stateful/join/StreamingSymmetricHashJoinHelper.scala#L249)
- 5 changes · [common/unsafe/src/main/java/org/apache/spark/unsafe/types/UTF8String.java](https://github.com/apache/spark/blob/dfbe26df1a2ce33b7d68ee6388021cf08bc972c2/common/unsafe/src/main/java/org/apache/spark/unsafe/types/UTF8String.java#L735)

## velox

- 7 changes · [velox/dwio/nimble/selective/ReaderBase.cpp](https://github.com/facebookincubator/velox/blob/2d16923c2097d1bbc1d41bd2899924ce5e58f76b/velox/dwio/nimble/selective/ReaderBase.cpp#L35)
- 6 changes · [velox/connectors/paimon/aggregate/CollectionAggregators.cpp](https://github.com/facebookincubator/velox/blob/ed14c2c55fb224161d53bdc8a61165f7cb435887/velox/connectors/paimon/aggregate/CollectionAggregators.cpp#L1222)
- 5 changes · [velox/connectors/paimon/PaimonBucketFunction.cpp](https://github.com/facebookincubator/velox/blob/7e425d19898fdea3849917972bc26773ad76aaaf/velox/connectors/paimon/PaimonBucketFunction.cpp#L32)
- 4 changes · [velox/connectors/paimon/PaimonBinaryRow.cpp](https://github.com/facebookincubator/velox/blob/75401a513e7888919ebd9fd7d294758d66f99368/velox/connectors/paimon/PaimonBinaryRow.cpp#L26)
- 4 changes · [velox/connectors/paimon/PaimonBinaryRow.h](https://github.com/facebookincubator/velox/blob/75401a513e7888919ebd9fd7d294758d66f99368/velox/connectors/paimon/PaimonBinaryRow.h#L28)
