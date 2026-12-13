#pragma once
#include "telemetry.h"
typedef bool (*hmi_command_fn)(const char *json);
void hmi_ui_create(hmi_command_fn command);
// notice: aviso que ocupa a linha de estado (desligamento, recusa); "" = estado normal.
void hmi_ui_update(const hmi_state_t *state, bool stale, const char *storage, const char *notice);
