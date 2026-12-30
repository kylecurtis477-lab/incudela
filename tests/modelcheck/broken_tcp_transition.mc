# Deliberately invalid TCP transition: TS_TW jumps directly to TS_EST bypassing CLOSED
model tcp broken-tcp-transition
state CLOSED TS_SYN TS_EST TS_TW TS_FAIL
initial CLOSED
transition CLOSED connect_syn TS_SYN
transition TS_SYN recv_synack TS_EST
transition TS_EST active_close TS_TW
transition TS_TW recv_syn TS_EST
transition TS_TW 2msl_expire CLOSED
transition TS_SYN rst TS_FAIL
transition TS_FAIL close CLOSED
