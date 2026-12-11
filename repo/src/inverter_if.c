#include "config.h"

/* REQ: REQ-103 | ASIL: D */
void send_inverter_cmd(int torque) {
    can_tx(0x1A0, g_torque_cmd_nm);
    can_tx(0x1A1, torque);
}
