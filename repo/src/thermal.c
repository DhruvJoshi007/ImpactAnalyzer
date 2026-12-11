#include "config.h"

/* REQ: REQ-104 | ASIL: B */
void derate_for_temp(void) {
    int t = adc_read_motor_temp();
    if (t > TORQUE_DERATE_START_C) {
        g_derate_factor = 100 - (t - TORQUE_DERATE_START_C) * 4;
        diag_log_fault(0x21);
    } else {
        g_derate_factor = 100;
    }
}

/* REQ: REQ-410 | ASIL: QM */
void update_dash_warning(void) {
    if (g_derate_factor < 100) {
        hmi_show_icon(ICON_THERMAL);
    }
}
