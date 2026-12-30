# Deliberately broken TCP model: TS_TW has no transition back to CLOSED (TCB leak)
model tcp broken-tcp-leak
state CLOSED TS_SYN TS_EST TS_TW
initial CLOSED
transition CLOSED connect_syn TS_SYN
transition TS_SYN close CLOSED
transition TS_SYN recv_synack TS_EST
transition TS_EST passive_close CLOSED
transition TS_EST active_close TS_TW
