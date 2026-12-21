/* The two scheduling rules from decoder.py with the same timing and tie order.
 * All arrays and scratch storage are allocated by the caller.
 */
#include <math.h>
#include <string.h>

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif

enum { OUTBOUND, INBOUND, LOAD, SERVICE, RETURN, EARLIEST, LATEST, FIELDS };
static const double EPS = 1e-7;

static double maximum(double a, double b) {
    return a < b ? b : a;
}

static double duration(const double *order) {
    return order[LOAD] + order[OUTBOUND] + order[SERVICE] + order[INBOUND] + order[RETURN];
}

static int trip(const double *order, double clock, double shift_end, double *times) {
    double start = maximum(clock, order[EARLIEST] - order[LOAD] - order[OUTBOUND]);
    double arrival = start + order[LOAD] + order[OUTBOUND];
    double service = maximum(arrival, order[EARLIEST]);
    double finish = service + order[SERVICE] + order[INBOUND] + order[RETURN];
    times[0] = start;
    times[1] = service;
    times[2] = finish;
    return service <= order[LATEST] + EPS && finish <= shift_end + EPS;
}

static int insert_eval(const double *orders, const int *seq, int length, int id,
                       int position, const double *shift, double *score) {
    double clock = shift[0], first = 0.0, times[3];
    for (int p = 0; p <= length; ++p) {
        int next = p == position ? id : seq[p - (p > position)];
        if (!trip(orders + FIELDS * next, clock, shift[1], times)) return 0;
        if (p == 0) first = times[0];
        clock = times[2];
    }
    score[0] = clock - first;
    score[1] = clock;
    return 1;
}

API void decode_benchmark(int n, int k, int insertion, const double *orders,
                          const double *shifts, const int *permutation, int *seq,
                          int *lengths, double *spans, int *truck, double *timing,
                          double *result) {
    memset(lengths, 0, k * sizeof(int));
    int missing = 0, used = 0;
    double active = 0.0, makespan = 0.0;
    for (int p = 0; p < n; ++p) {
        int id = permutation[p], best = -1, best_pos = -1;
        double best0 = INFINITY, best1 = INFINITY, selected[3];
        const double *order = orders + FIELDS * id;
        /* First try used trucks. Among identical candidates the first wins. */
        for (int active_only = 1; active_only >= 0 && best == -1; --active_only) {
            for (int v = 0; v < k; ++v) {
                int length = lengths[v];
                if ((length > 0) != active_only) continue;
                const double *shift = shifts + 2 * v;
                if (insertion) {
                    /* A sequence cannot fit when its productive workload exceeds its shift.
                     * Keep a margin for the feasibility tolerance and floating-point sums. */
                    double load = length ? spans[2 * v] : 0.0;
                    if (load + duration(order) > shift[1] - shift[0] + 1e-6) continue;
                    for (int pos = 0; pos <= length; ++pos) {
                        double score[2];
                        if (insert_eval(orders, seq + n * v, length, id, pos, shift, score)
                            && (score[0] < best0 || (score[0] == best0 && score[1] < best1))) {
                            best = v; best_pos = pos; best0 = score[0]; best1 = score[1];
                        }
                    }
                } else {
                    double candidate[3];
                    double clock = length ? spans[2 * v + 1] : shift[0];
                    if (trip(order, clock, shift[1], candidate)
                        && (candidate[2] < best0 || (candidate[2] == best0 && candidate[0] < best1))) {
                        best = v; best0 = candidate[2]; best1 = candidate[0];
                        memcpy(selected, candidate, sizeof(selected));
                    }
                }
            }
        }
        truck[id] = best;
        if (best < 0) { ++missing; continue; }
        if (lengths[best] == 0) ++used;
        if (insertion) {
            int *position = seq + n * best + best_pos;
            memmove(position + 1, position, (lengths[best] - best_pos) * sizeof(int));
            *position = id;
            spans[2 * best] = (lengths[best] ? spans[2 * best] : 0.0) + duration(order);
        } else {
            if (lengths[best] == 0) spans[2 * best] = selected[0];
            spans[2 * best + 1] = selected[2];
            memcpy(timing + 3 * id, selected, sizeof(selected));
        }
        ++lengths[best];
    }

    for (int v = 0; v < k; ++v) {
        if (lengths[v] == 0) continue;
        if (insertion) {
            const double *shift = shifts + 2 * v;
            double clock = shift[0];
            for (int p = 0; p < lengths[v]; ++p) {
                int id = seq[n * v + p];
                double *times = timing + 3 * id;
                trip(orders + FIELDS * id, clock, shift[1], times);
                if (p == 0) spans[2 * v] = times[0];
                clock = times[2];
            }
            spans[2 * v + 1] = clock;
        }
        active += spans[2 * v + 1] - spans[2 * v];
        makespan = maximum(makespan, spans[2 * v + 1]);
    }
    result[0] = missing;
    result[1] = used;
    result[2] = active;
    result[3] = makespan;
}
