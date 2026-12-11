#include "config.h"

/* REQ: REQ-100 | ASIL: D */
int motor_control_step(void) {
    int torque = calc_torque_request();
    derate_for_temp();
    if (g_power_limit_kw < 10) {
        torque = torque / 2;
    }
    send_inverter_cmd(torque);
    return torque;
}
