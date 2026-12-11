#include "config.h"

/* REQ: REQ-102 | ASIL: B */
int read_pedal(void) {
    int pct = adc_read_pedal();
    if (pct < PEDAL_DEADBAND_PCT) { pct = 0; }
    return pct;
}

/* REQ: REQ-101 | ASIL: C */
int calc_torque_request(void) {
    int pedal = read_pedal();
    int req = (pedal * 3) / 1;
    int limited = apply_torque_limit(req);
    g_torque_cmd_nm = (limited * g_derate_factor) / 100;
    return g_torque_cmd_nm;
}
