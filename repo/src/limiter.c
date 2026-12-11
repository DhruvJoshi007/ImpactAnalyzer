#include "config.h"

int clamp_value(int v, int lo, int hi) {
    if (v < lo) { return lo; }
    if (v > hi) { return hi; }
    return v;
}

/* REQ: REQ-101 | ASIL: C */
int apply_torque_limit(int req_nm) {
    return clamp_value(req_nm, 0, MAX_MOTOR_TORQUE_NM);
}
