#pragma once
#include <stdbool.h>
#include <stddef.h>
void hmi_storage_start(void);
void hmi_storage_enqueue(const char *line,size_t length,void *context);
void hmi_storage_status(char *out,size_t capacity);
// true: grava o que esta na fila, fecha o arquivo (o aparelho vai desligar) e para de gravar.
// false: volta a gravar num arquivo novo.
void hmi_storage_pause(bool pause);
