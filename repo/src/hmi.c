#include "config.h"

/* REQ: REQ-411 | ASIL: QM */
void update_dash_torque_gauge(int torque_nm) {
    int pct = (torque_nm * 100) / MAX_MOTOR_TORQUE_NM;
    hmi_set_gauge(GAUGE_TORQUE, pct);
}
