# Enlace P4 <-> C6 (quadros com CRC-32), em C: o mesmo arquivo serve ao firmware do P4.
idf_component_register(SRCS "c6_link.c" INCLUDE_DIRS ".")
