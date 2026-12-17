# Lógica do C6 sem ESP-IDF (testada no PC por tests/test_rede_c6.py). O roteador MQTT é o mesmo
# do S3, usado direto da pasta dele para os tópicos nunca divergirem.
set(iot "${CMAKE_CURRENT_LIST_DIR}/../../../analyzer_esp32s3/lib/iot")
idf_component_register(
  SRCS "c6_app.cpp" "json_flat.cpp" "${iot}/mqtt_route.cpp"
  INCLUDE_DIRS "." "${iot}"
  REQUIRES c6_link)
