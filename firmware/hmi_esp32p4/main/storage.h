#pragma once
#include <stddef.h>
void hmi_storage_start(void);
void hmi_storage_enqueue(const char *line,size_t length,void *context);
void hmi_storage_status(char *out,size_t capacity);
