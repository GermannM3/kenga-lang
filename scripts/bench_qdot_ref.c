/* C baseline for docs/BENCH.md: exact int8 dot product workload.
 * 64 rows x 2048 dims x 2000 reps, int8 inputs, int64 accumulator.
 * Build: gcc -O2 -std=c99 scripts/bench_qdot_ref.c -o bench_qdot_ref
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
  const int dim = 2048, rowsn = 64, reps = 2000;
  int8_t *w = (int8_t *)malloc((size_t)dim);
  int8_t *row = (int8_t *)malloc((size_t)dim);
  int64_t acc = 0;
  int i, r, it, d;
  if (!w || !row) return 1;
  for (i = 0; i < dim; i++) {
    w[i] = (int8_t)((i % 251) - 125);
    row[i] = (int8_t)(((i * 7) % 251) - 125);
  }
  for (it = 0; it < reps; it++) {
    for (r = 0; r < rowsn; r++) {
      int64_t s = 0;
      for (d = 0; d < dim; d++) s += (int64_t)row[d] * (int64_t)w[d];
      acc += s;
    }
  }
  printf("qdot ref=c checksum=%lld\n", (long long)acc);
  free(w);
  free(row);
  return 0;
}
