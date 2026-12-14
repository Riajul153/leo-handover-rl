/*
 * LEO: E2SM-RC Handover Control xApp (FlexRIC).
 *
 * Connects to the Near-RT RIC, finds the gNB-CU E2 node that advertises RC CONTROL Style 3
 * ("Connected Mode Mobility Control"), then listens on UDP 127.0.0.1:<LEO_RC_PORT, default 36500>.
 * Each datagram "HO <rrc_ue_id> <target_pci>" becomes one RIC CONTROL REQUEST over E2:
 *   header  : E2SM-RC control header format 1, RIC style 3, control action 1 (Handover Control), UE ID (gNB UE ID)
 *   message : E2SM-RC control message format 1, RAN parameter 1 (Target Primary Cell ID) = target_pci
 * The CU's E2 agent executes it as an F1 handover. Replies "OK <control round trip in us>".
 * "QUIT" stops the xApp.
 *
 * Usage: xapp_rc_ho -c flexric.conf -p <flexric sm lib dir>
 */
#include "../../../../src/xApp/e42_xapp_api.h"
#include "../../../../src/sm/rc_sm/ie/rc_data_ie.h"
#include "../../../../src/util/ngran_types.h"
#include "../../../../src/util/time_now_us.h"

#include <arpa/inet.h>
#include <assert.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static const uint32_t RC_RAN_FUNC_ID = 3;

static bool node_has_rc_ho(e2_node_connected_xapp_t const* n)
{
  for (size_t i = 0; i < n->len_rf; i++) {
    sm_ran_function_t const* rf = &n->rf[i];
    if (rf->id != RC_RAN_FUNC_ID || rf->defn.type != RC_RAN_FUNC_DEF_E || rf->defn.rc.ctrl == NULL)
      continue;
    for (size_t s = 0; s < rf->defn.rc.ctrl->sz_seq_ctrl_style; s++)
      if (rf->defn.rc.ctrl->seq_ctrl_style[s].style_type == 3)
        return true;
  }
  return false;
}

static rc_ctrl_req_data_t gen_ho_ctrl(uint64_t rrc_ue_id, int64_t target_pci)
{
  rc_ctrl_req_data_t c = {0};
  c.hdr.format = FORMAT_1_E2SM_RC_CTRL_HDR;
  c.hdr.frmt_1.ric_style_type = 3; // Connected Mode Mobility Control
  c.hdr.frmt_1.ctrl_act_id = 1;    // Handover Control
  c.hdr.frmt_1.ue_id.type = GNB_UE_ID_E2SM;
  c.hdr.frmt_1.ue_id.gnb.amf_ue_ngap_id = rrc_ue_id;
  c.hdr.frmt_1.ue_id.gnb.guami.plmn_id.mcc = 1; // testbed PLMN 001/01
  c.hdr.frmt_1.ue_id.gnb.guami.plmn_id.mnc = 1;
  c.hdr.frmt_1.ue_id.gnb.guami.plmn_id.mnc_digit_len = 2;
  c.hdr.frmt_1.ue_id.gnb.ran_ue_id = calloc(1, sizeof(uint64_t));
  assert(c.hdr.frmt_1.ue_id.gnb.ran_ue_id != NULL);
  *c.hdr.frmt_1.ue_id.gnb.ran_ue_id = rrc_ue_id;

  c.msg.format = FORMAT_1_E2SM_RC_CTRL_MSG;
  c.msg.frmt_1.sz_ran_param = 1;
  c.msg.frmt_1.ran_param = calloc(1, sizeof(seq_ran_param_t));
  assert(c.msg.frmt_1.ran_param != NULL);
  seq_ran_param_t* p = &c.msg.frmt_1.ran_param[0];
  p->ran_param_id = 1; // Target Primary Cell ID
  p->ran_param_val.type = ELEMENT_KEY_FLAG_FALSE_RAN_PARAMETER_VAL_TYPE;
  p->ran_param_val.flag_false = calloc(1, sizeof(ran_parameter_value_t));
  assert(p->ran_param_val.flag_false != NULL);
  p->ran_param_val.flag_false->type = INTEGER_RAN_PARAMETER_VALUE;
  p->ran_param_val.flag_false->int_ran = target_pci;
  return c;
}

int main(int argc, char* argv[])
{
  fr_args_t args = init_fr_args(argc, argv);
  init_xapp_api(&args);
  sleep(1);

  e2_node_arr_xapp_t nodes = {0};
  int cu = -1;
  for (int attempt = 0; attempt < 60 && cu < 0; attempt++) {
    nodes = e2_nodes_xapp_api();
    for (size_t i = 0; i < nodes.len; i++) {
      ngran_node_t t = nodes.n[i].id.type;
      if ((t == ngran_gNB_CU || t == ngran_gNB || t == ngran_gNB_CUCP) && node_has_rc_ho(&nodes.n[i])) {
        cu = (int)i;
        break;
      }
    }
    if (cu < 0) {
      free_e2_node_arr_xapp(&nodes);
      sleep(1);
    }
  }
  if (cu < 0) {
    fprintf(stderr, "[RC-HO xApp] no E2 node with RC Handover Control (style 3) found\n");
    return 1;
  }
  printf("[RC-HO xApp] %d E2 nodes; using node %d (ngran type %d) for E2SM-RC Handover Control\n", (int)nodes.len, cu,
         (int)nodes.n[cu].id.type);
  fflush(stdout);

  const char* port_env = getenv("LEO_RC_PORT");
  int port = port_env ? atoi(port_env) : 36500;
  int sock = socket(AF_INET, SOCK_DGRAM, 0);
  assert(sock >= 0);
  struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(port)};
  inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
  int rc = bind(sock, (struct sockaddr*)&addr, sizeof(addr));
  assert(rc == 0 && "bind failed");
  printf("[RC-HO xApp] listening on udp 127.0.0.1:%d\n", port);
  fflush(stdout);

  char buf[256];
  for (;;) {
    struct sockaddr_in from = {0};
    socklen_t fl = sizeof(from);
    ssize_t n = recvfrom(sock, buf, sizeof(buf) - 1, 0, (struct sockaddr*)&from, &fl);
    if (n <= 0)
      continue;
    buf[n] = '\0';
    if (strncmp(buf, "QUIT", 4) == 0)
      break;
    unsigned long long ue = 0;
    long long target = -1;
    if (sscanf(buf, "HO %llu %lld", &ue, &target) < 1) {
      sendto(sock, "ERR", 3, 0, (struct sockaddr*)&from, fl);
      continue;
    }
    rc_ctrl_req_data_t ctrl = gen_ho_ctrl(ue, target);
    int64_t t0 = time_now_us();
    control_sm_xapp_api(&nodes.n[cu].id, RC_RAN_FUNC_ID, &ctrl);
    int64_t dt = time_now_us() - t0;
    free_rc_ctrl_req_data(&ctrl);
    printf("[RC-HO xApp] RIC CONTROL (E2SM-RC style 3, action 1) sent: UE %llu target %lld, %ld us\n", ue, target, (long)dt);
    fflush(stdout);
    char out[64];
    int m = snprintf(out, sizeof(out), "OK %ld", (long)dt);
    sendto(sock, out, m, 0, (struct sockaddr*)&from, fl);
  }

  close(sock);
  free_e2_node_arr_xapp(&nodes);
  while (try_stop_xapp_api() == false)
    usleep(1000);
  printf("[RC-HO xApp] stopped\n");
  return 0;
}
