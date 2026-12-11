#include "config.h"

/* REQ: REQ-201 | ASIL: D */
int compute_regen_limit(int speed_kph) {
    int lim = MAX_MOTOR_TORQUE_NM * 40 / 100;
    if (lim > MAX_REGEN_TORQUE_NM) { lim = MAX_REGEN_TORQUE_NM; }
    g_regen_limit_nm = lim;
    return lim;
}

/* REQ: REQ-201 | ASIL: D */
void brake_blend_step(int brake_req_nm) {
    int regen = clamp_value(brake_req_nm, 0, g_regen_limit_nm);
    hydraulic_request(brake_req_nm - regen);
}
