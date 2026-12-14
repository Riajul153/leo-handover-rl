"""LEO patch for OAI's E2 agent (ran_func_rc.c): add E2SM-RC CONTROL Style 3 'Connected Mode Mobility Control',
action 1 'Handover Control', executed by the CU RRC as an F1 handover. Idempotent: refuses to patch twice."""
import sys

p = sys.argv[1]
s = open(p).read()
if "leo_rc_handover_ctrl" in s:
    sys.exit("already patched")

a = "  ctrl->sz_seq_ctrl_style = 1;"
assert s.count(a) == 1
s = s.replace(a, "  ctrl->sz_seq_ctrl_style = 2; // LEO: + Style 3 Connected Mode Mobility Control")

anchor = """  ctrl_style->sz_ran_param_ctrl_out = 0;
  ctrl_style->ran_param_ctrl_out = NULL;
}

static ran_function_name_t fill_rc_ran_func_name"""
assert s.count(anchor) == 1
style3 = """  ctrl_style->sz_ran_param_ctrl_out = 0;
  ctrl_style->ran_param_ctrl_out = NULL;

  // LEO: CONTROL Style 3 "Connected Mode Mobility Control", action 1 "Handover Control" (O-RAN E2SM-RC 7.6.4.1).
  // The RIC names the UE in the control header; the CU RRC then runs the F1 handover to the other DU.
  seq_ctrl_style_t* ho_style = &ctrl->seq_ctrl_style[1];
  ho_style->style_type = 3;
  const char ho_style_name[] = "Connected Mode Mobility Control";
  ho_style->name = cp_str_to_ba(ho_style_name);
  ho_style->hdr = FORMAT_1_E2SM_RC_CTRL_HDR;
  ho_style->msg = FORMAT_1_E2SM_RC_CTRL_MSG;
  ho_style->call_proc_id_type = NULL;
  ho_style->out_frmt = FORMAT_1_E2SM_RC_CTRL_OUT;
  ho_style->sz_seq_ctrl_act = 1;
  ho_style->seq_ctrl_act = calloc(1, sizeof(seq_ctrl_act_2_t));
  assert(ho_style->seq_ctrl_act != NULL && "Memory exhausted");
  ho_style->seq_ctrl_act[0].id = 1;
  const char ho_act_name[] = "Handover Control";
  ho_style->seq_ctrl_act[0].name = cp_str_to_ba(ho_act_name);
  ho_style->seq_ctrl_act[0].sz_seq_assoc_ran_param = 1;
  ho_style->seq_ctrl_act[0].assoc_ran_param = calloc(1, sizeof(seq_ran_param_3_t));
  assert(ho_style->seq_ctrl_act[0].assoc_ran_param != NULL && "Memory exhausted");
  ho_style->seq_ctrl_act[0].assoc_ran_param[0].id = 1;
  const char ho_target_name[] = "Target Primary Cell ID";
  ho_style->seq_ctrl_act[0].assoc_ran_param[0].name = cp_str_to_ba(ho_target_name);
  ho_style->seq_ctrl_act[0].assoc_ran_param[0].def = NULL;
  ho_style->sz_ran_param_ctrl_out = 0;
  ho_style->ran_param_ctrl_out = NULL;
}

static ran_function_name_t fill_rc_ran_func_name"""
s = s.replace(anchor, style3)

w = "sm_ag_if_ans_t write_ctrl_rc_sm(void const* data)\n{"
assert s.count(w) == 1
handler = r"""// LEO: E2SM-RC Handover Control -> CU RRC F1 handover (same routine as the CU telnet `ci trigger_f1_ho`)
static sm_ag_if_ans_t leo_rc_handover_ctrl(rc_ctrl_req_data_t const* ctrl)
{
  sm_ag_if_ans_t ans = {.type = CTRL_OUTCOME_SM_AG_IF_ANS_V0};
  ans.ctrl_out.type = RAN_CTRL_V1_3_AGENT_IF_CTRL_ANS_V0;
  if (RC.nrrrc == NULL || RC.nrrrc[0] == NULL) {
    printf("[E2 AGENT][RC] Handover Control received on a node without RRC (not the CU): ignored\n");
    return ans;
  }
  gNB_RRC_INST *rrc = RC.nrrrc[0];
  uint32_t rrc_ue_id = 0;
  const ue_id_e2sm_t *id = &ctrl->hdr.frmt_1.ue_id;
  if (id->type == GNB_UE_ID_E2SM && id->gnb.ran_ue_id != NULL)
    rrc_ue_id = (uint32_t)*id->gnb.ran_ue_id;
  else if (id->type == GNB_UE_ID_E2SM && id->gnb.gnb_cu_ue_f1ap_lst_len > 0)
    rrc_ue_id = id->gnb.gnb_cu_ue_f1ap_lst[0];
  if (rrc_gNB_get_ue_context(rrc, rrc_ue_id) == NULL) { // fall back to the only UE (single-UE testbed)
    rrc_gNB_ue_context_t *ue_p = NULL;
    rrc_ue_id = 0;
    RB_FOREACH(ue_p, rrc_nr_ue_tree_s, &rrc->rrc_ue_head) {
      rrc_ue_id = ue_p->ue_context.rrc_ue_id;
      break;
    }
  }
  int64_t target = -1;
  if (ctrl->msg.frmt_1.sz_ran_param > 0
      && ctrl->msg.frmt_1.ran_param[0].ran_param_val.type == ELEMENT_KEY_FLAG_FALSE_RAN_PARAMETER_VAL_TYPE)
    target = ctrl->msg.frmt_1.ran_param[0].ran_param_val.flag_false->int_ran;
  printf("[E2 AGENT][RC] Handover Control (style 3, action 1): RRC UE %u, requested target %ld\n", rrc_ue_id, (long)target);
  if (rrc_ue_id != 0)
    nr_HO_F1_trigger_telnet(rrc, rrc_ue_id);
  return ans;
}

"""
s = s.replace(w, handler + w)

c = '  assert(ctrl->hdr.frmt_1.ctrl_act_id == 2 && "Currently only QoS flow mapping configuration supported");'
assert s.count(c) == 1
s = s.replace(c, "  if (ctrl->hdr.frmt_1.ric_style_type == 3 && ctrl->hdr.frmt_1.ctrl_act_id == 1) // LEO\n"
                 "    return leo_rc_handover_ctrl(ctrl);\n" + c)

inc = '#include "common/ran_context.h"'
assert s.count(inc) == 1
s = s.replace(inc, inc + '\n#include "openair2/RRC/NR/nr_rrc_defs.h"\n#include "openair2/RRC/NR/rrc_gNB_UE_context.h"'
                         '\n#include "openair2/RRC/NR/rrc_gNB_mobility.h"')
open(p, "w").write(s)
print("patched")
