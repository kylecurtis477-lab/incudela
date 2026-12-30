# Corrected Incudela TCP TCB state machine
model tcp good-tcp
state CLOSED TS_ARP TS_SYN TS_SYNR TS_EST TS_TW TS_FAIL
initial CLOSED
transition CLOSED connect_arp TS_ARP
transition CLOSED connect_syn TS_SYN
transition CLOSED recv_syn TS_SYNR
transition TS_ARP arp_ok TS_SYN
transition TS_ARP arp_timeout TS_FAIL
transition TS_ARP close CLOSED
transition TS_SYN recv_synack TS_EST
transition TS_SYN syn_timeout TS_FAIL
transition TS_SYN icmp_err TS_FAIL
transition TS_SYN rst TS_FAIL
transition TS_SYN close CLOSED
transition TS_SYNR recv_ack TS_EST
transition TS_SYNR synr_timeout TS_FAIL
transition TS_SYNR rst TS_FAIL
transition TS_SYNR close CLOSED
transition TS_EST send_data TS_EST
transition TS_EST recv_data TS_EST
transition TS_EST recv_ack TS_EST
transition TS_EST active_close TS_TW
transition TS_EST passive_close CLOSED
transition TS_EST rst TS_FAIL
transition TS_EST rto_fail TS_FAIL
transition TS_TW 2msl_expire CLOSED
transition TS_TW recycle CLOSED
transition TS_FAIL close CLOSED
