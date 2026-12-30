# Deliberately invalid TCP transition: payload sent before handshake completes (in TS_SYN)
model tcp broken-tcp-data
state CLOSED TS_SYN TS_EST TS_FAIL
initial CLOSED
transition CLOSED connect_syn TS_SYN
transition TS_SYN send_data TS_SYN
transition TS_SYN recv_synack TS_EST
transition TS_EST passive_close CLOSED
transition TS_SYN rst TS_FAIL
transition TS_FAIL close CLOSED
