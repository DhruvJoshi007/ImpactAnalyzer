#include "config.h"

/* REQ: REQ-301 | ASIL: C */
int estimate_peak_current(void) {
    int i_motor = (MAX_MOTOR_TORQUE_NM * g_motor_speed) / 9550;
    int i_max = BATTERY_MAX_DISCHARGE_A;
    g_peak_current_a = (i_motor < i_max) ? i_motor : i_max;
    return g_peak_current_a;
}

/* REQ: REQ-301 | ASIL: C */
void bms_current_guard(void) {
    if (g_peak_current_a > BATTERY_MAX_DISCHARGE_A) {
        g_power_limit_kw = 5;
    } else {
        g_power_limit_kw = 60;
    }
}

/* REQ: REQ-302 | ASIL: C */
void bms_check_cell_temp(void) {
    if (adc_read_cell_temp() > CELL_TEMP_LIMIT_C) {
        diag_log_fault(0x31);
    }
}
