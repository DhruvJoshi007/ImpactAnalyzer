#include "config.h"

/* REQ: REQ-900 | ASIL: QM */
void diag_log_fault(int code) {
    nvm_write_dtc(code);
}
