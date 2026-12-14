# LEO: E2SM-RC Handover Control relay xApp
add_executable(xapp_rc_ho xapp_rc_ho.c)
target_link_libraries(xapp_rc_ho PUBLIC e42_xapp -pthread -lsctp -ldl -lm)
