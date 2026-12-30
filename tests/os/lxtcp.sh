#!/bin/bash
# Item 9: AF_INET and AF_INET6 SOCK_STREAM over a NIC (examples/kernel/tcp.cudi). Boots the kernel ISO
# twice, once with a legacy virtio-net and once with an e1000, each on a QEMU user network whose
# guestfwd sends 10.0.2.100:7777 to `tee -a GOT` on the host (a per-connection host peer that echoes
# every byte and keeps a copy), and runs `run lxipc tcp` in the compat sandbox: a child without the
# /net grant gets EACCES, the unused on-link 10.0.2.99 gets EHOSTUNREACH (no ARP reply), 10.0.2.2:1 (a
# closed host port; slirp answers the SYN with a RST) gets ECONNREFUSED, then two real connections to
# 10.0.2.100:7777: 12000 bytes echoed (more than the 4096-byte send and receive windows) +
# shutdown(SHUT_WR) + EOF, and 30 bytes echoed + close(). A non-blocking connect
# (SOCK_NONBLOCK and F_SETFL) returns EINPROGRESS; a second connect while ARP / NDP is still in
# progress is EALREADY; ppoll and SO_ERROR then report EHOSTUNREACH, ECONNREFUSED, or an
# established connection to the host peer (handshake only, no extra payload).
# TIME_WAIT: after connection 1 (we sent the first FIN) `run lxipc tcp` / `tcp6` check that its
# local port is held: a bind is EADDRINUSE, a SO_REUSEADDR bind works but its connect to the same
# peer (same 4-tuple) is EADDRNOTAVAIL, and the port is free again after 2 MSL (3 s here, see the
# ISO copy below) but not before 1.5 s; the session-end "tcp: TIME_WAIT" summary must account for
# every Tcb that entered it.
# IPv6: guestfwd is IPv4 only, so each boot also starts tests/os/tcp6peer (built here from Cuditor) on
# the host's [::1] at a port the host picks; slirp hands the guest's [fec0::2]:PORT to [::1]:PORT.
# `run lxipc tcp6 PORT RSTPORT` then checks EACCES without /net, EHOSTUNREACH for the unused on-link fec0::99
# (no Neighbor Advertisement), ECONNREFUSED for [fec0::2]:1, the same two connections over IPv6, and a third handshake-only non-blocking connect (the peer is started with N=3 so it is still listening; the host copy stays 12030 bytes).
# Peer RST / ECONNRESET: each slirp boot also has a guestfwd 10.0.2.100:7779 that runs
# tests/os/rstpeer.cud (built here from Cuditor) once per connection, and starts a second rstpeer
# listening on [::1] (PORT written to fd 4; `run lxipc tcp6 PORT RSTPORT`). After an established
# write the peer abort-closes (SO_LINGER 0), so the host kernel sends RST. `run lxipc tcp` and
# `tcp6` each make three connections (one RST kills the socket) and require POLLERR, then
# ECONNRESET once each from read, write and SO_ERROR. Those connections are not part of the 12030-byte
# copies and do not enter TIME_WAIT. The IPv6 rstpeer log must contain exactly three
# "rstpeer: aborted connection" lines. The slirp boots' marks also include the boot self-test line
# "sock: TCP poll self-test OK: peer RST -> POLLERR and POLLHUP (24) ..." (kdebug.cudi kdbg_sock_poll:
# the readiness ppoll computes under rq_lock for a peer RST with the wire end held or released, and
# after a peer FIN).
# Each boot's host copies (guestfwd and tcp6peer) must each start with exactly the 12030 bytes the
# guest sent (cmp against the same lines built here in shell). After those checks, two sandboxes
# (`run lxipc tcp2 a &`, then `run lxipc tcp2 b` only after a's established line is already on
# the console) connect to 10.0.2.100:7777 while both sockets are still up; each sends a unique
# 64-byte payload (TCP2A/ and TCP2B/) and holds the connection so they overlap.
# The IPv4 host copy must contain both payloads, and the two local ports printed in the log must
# differ (NIC-side ephemeral allocation is global across sandboxes).
# Inbound TCP (kernel tcp.cudi passive open): each boot also has a hostfwd 127.0.0.1:HP ->
# 10.0.2.15:7001 (HP picked by `tcpinpeer port`) and a guestfwd 10.0.2.100:7778 that runs
# tests/os/tcpinpeer.cud (built here from Cuditor) as a control peer. `run lxipc tcpin` asks it to
# connect in: with only an INADDR_ANY listener the SYN is refused (RST, slirp closes the host side);
# a listener bound to 10.0.2.15:7001 accepts a connection that carries 12000 bytes in and back
# (the host copy must be exactly the 12000 bytes it sent); with backlog 1 and one connection queued,
# a second SYN is refused and the queued one is still accepted; without /net a bind to 10.0.2.15
# is EACCES. Each boot then finishes the
# usual shell session (no leaked frames or heap: the TCP worker thread is reaped) and kexecs, so hw_quiesce stops the
# worker first.
# Inbound TCP over IPv6: QEMU 10's hostfwd is IPv4 only, so for each NIC a third boot (the full
# shell session plus `run lxipc tcpin6`, FORGE_BOOT_LXTCPIN6) puts that NIC on a QEMU stream netdev
# connected to tests/os/tcpin6peer.cud (built here from Cuditor), which is the guest's whole
# network: fec0::98 (not fec0::99, which the main `run lxipc` needs silent). Once the guest's
# listeners exist it sends a SYN to [fec0::98]:7000 that the peer refuses (RST) as the ready
# signal; the peer then resolves fec0::15 by a Neighbor Solicitation to its solicited-node group
# (the e1000 multicast filter must pass it) and connects in to
# [fec0::15]:7001 with 12000 bytes (its copy of the echo must be exactly those bytes), checks a
# SYN to 7002 with no listener is refused (RST), queues B1 on 7003 (backlog 1), checks its second
# SYN there is refused (RST), then connects to 7004, which the guest accepts first as the sign
# that the refusal happened. Then inbound UDP over IPv6 on the same boot: from a second address the
# guest has never seen, fec0::97 at 52:54:00:00:00:97, the peer sends 500 bytes from
# [fec0::97]:40010 to [fec0::15]:7001, where two SO_REUSEADDR sockets wait; the newer echoes them
# (the peer requires the guest's Neighbor Solicitation for fec0::97 first and the echo in a frame to
# that MAC), then gets "IN6 ok"; the boot also needs "udp: 1 datagrams sent, 4 received, 0 for no
# socket, 0 unresolved, 0 dropped" (2 of the 4 are step F's "SYN GO" and "FLOOD done", below) and the peer log's "tcpin6peer: U 500 bytes" line. Its log must
# end with "tcpin6peer: done ok".
# SYN-RCVD caps (kernel tcp.cudi tcp_synr_why) on the same boot, after tcpin6: `run lxipc synfl &` listens on
# [fec0::15]:7005 and :7006 (backlog 8) and sends a ready signal to [fec0::98]:7009; once its listening line is
# on the console, `run lxipc syncon` in a second sandbox sends its own to 7012 and waits for "SYN GO". The
# peer's step F floods SYNs it never ACKs: 2 to 7005 are held (SYN-ACK), the 3rd to 7005 (2 per listener) and
# one to 7006 (2 in total) get RSTs; after "SYN GO" syncon's connect to [fec0::98]:7010 is answered only once
# one more SYN to 7006 was still refused, carries "SYNCONN ok" and sees the peer's FIN; after the held
# handshakes time out a SYN to 7005 is taken again, and "FLOOD done" lets synfl check that nothing reached its
# accept queues. The boot needs the refusal lines (exactly three), the self-test line "tcp: SYN-RCVD cap
# self-test OK", the session-end "tcp: SYN-RCVD caps: 1 ... 2 ... 0 ..." line, no accepted line for 7005 /
# 7006, no reserve refusal, and the peer's five step-F log lines; the slirp boots must show no cap refusal.
# RFC 5961 (kernel tcp.cudi tcp_rst_check) on the same boot: the peer's step G checks RSTs in SYN-RCVD and its
# step E RSTs on the idle established connection D (in the window: challenge ACK; outside: no answer; D then
# closes cleanly). The boot needs both self-test lines ("tcp: SYN-RCVD RST self-test OK", "tcp: ESTABLISHED RST
# self-test OK"), the session-end "tcp: RFC 5961 RST check: 2 challenge ACKs ..., 2 RSTs outside the window
# ignored" line (one of each from G and from E) and the peer's G and E log lines. Step E also sends D two SYNs
# (RFC 5961 section 4, tcp.cudi tcp_sync_act), each must draw a challenge ACK, not a reset: the boot needs
# "tcp: ESTABLISHED SYN self-test OK" and "tcp: RFC 5961 SYN check: N challenge ACKs ..." with N at least 2.
# Keyed ISN (RFC 6528, kernel tcp.cudi tcp_iss): the boot needs "tcp: keyed ISN self-test OK" and "tcp: ISN key set
# at boot from 256 TSC jitter samples and N CPU RNG words", and the peer's step H line: two handshakes for one
# 4-tuple got ISNs the clock moved on (0 < ISN 2 - ISN 1 < 2^22).
# UDP (kernel udp.cudi): each slirp boot also starts tests/os/udppeer.cud (built here from Cuditor), with
# UDP sockets on the host's 127.0.0.1:PU and [::1]:PU (slirp's 10.0.2.2:PU and [fec0::2]:PU) and a free
# port HU for `hostfwd=udp:127.0.0.1:HU-10.0.2.15:7001`, and runs `run lxipc udp PU` (FORGE_BOOT_LXUDP):
# per family EACCES without /net, a NIC bind, 24 datagrams of 500 bytes and a connected 30-byte one
# echoed by the peer, the ENETUNREACH / EINVAL / EMSGSIZE errors, and on IPv4 500 bytes in through the
# hostfwd and back. Each peer copy (fd 1 IPv4, fd 3 IPv6) must be exactly the 12030 bytes built here,
# its log exactly "udppeer: inbound ok". ICMP port unreachable: the peer also names a closed port CU
# (`run lxipc udp PU CU`); per family one unconnected datagram and three connected ones go to it, slirp
# forwards the host's port unreachable, and the connected socket must see POLLERR, then ECONNREFUSED
# once each from read, write and SO_ERROR, while the unconnected one keeps no error. SO_REUSEADDR on the
# NIC port space, with no extra datagram: per family a port shared by two SO_REUSEADDR sockets and the
# other family (EADDRINUSE when either side lacks it), a twin connected to CU on the 24-echo port gets
# none of them, an unconnected twin bound after the connected socket does not get its echo, and on IPv4
# the newer of two unconnected sockets on 7001 gets the inbound 500 bytes. The session-end
# kernel lines must read "udp: 60 datagrams sent, 52 received, 0 for no socket, 0 unresolved, 0 dropped"
# and "udp: 8 port unreachable: 6 to a connected socket (ECONNREFUSED), 2 ignored (not connected to
# that peer), 0 for no socket". IPv4 broadcast: on these slirp boots the guest also checks EACCES
# without SO_BROADCAST and sends one limited broadcast "BCAST limited" to 255.255.255.255:PU with it
# (slirp rewrites only that, and 10.0.2.2, to the host's 127.0.0.1; 10.0.2.255 and multicast would go
# to the host's real network and are never sent here); udppeer logs it without keeping or echoing
# it, so its log must be exactly "udppeer: inbound ok" then "udppeer: limited broadcast seen", the two
# lines above are unchanged, and a third must read "udp: IPv4 broadcast: 1 sent, 0 received (0 copies
# queued, 0 dropped), 0 for no socket". Directed broadcast: for each NIC one more boot (oneb, the full
# shell session plus `run lxipc udpbc`, FORGE_BOOT_LXUDPBC) puts that NIC on a QEMU stream netdev to
# tests/os/bcastpeer.cud (built here from Cuditor; 10.0.2.98, the guest's whole network, so nothing
# reaches a real network). The guest binds 10.0.2.15:7010, 10.0.2.255:7010 twice and
# 255.255.255.255:7010 and sends "BCAST ready" to 10.0.2.255:7011; the peer checks it came in an
# ff:ff:ff:ff:ff:ff frame with valid checksums and sends SUBNET to 10.0.2.255:7010 and :7012, LIMITED
# to 255.255.255.255:7010 and UNICAST to 10.0.2.15:7010; each broadcast must reach every socket bound
# to its address and port and no other; a connected "BCAST done" ends it. The peer log must end with
# "bcastpeer: done ok" and the kernel lines read "udp: 0 datagrams sent, 1 received, 0 for no socket,
# 0 unresolved, 0 dropped" and "udp: IPv4 broadcast: 2 sent, 2 received (3 copies queued, 0
# dropped), 1 for no socket". Multicast: for each NIC one more boot (onem, the full shell session plus
# `run lxipc udpmc`, FORGE_BOOT_LXUDPMC) puts that NIC on a QEMU stream netdev to tests/os/mcastpeer.cud
# (built here from Cuditor; 10.0.2.98 and fec0::98, the guest's whole network, so no multicast reaches
# a real network). The guest checks the membership errnos, binds 239.1.2.3:7020 twice, 239.9.9.9:7020
# (never joined), 10.0.2.15:7020 and [ff05::4242]:7020, joins 239.1.2.3 and ff05::4242 and sends "MCAST
# ready4" to 239.1.2.3:7021 and "MCAST ready6" to [ff05::4242]:7021; the peer checks each came in its
# group-MAC frame (01:00:5e:01:02:03, 33:33:00:00:42:42) with TTL / hop limit 1 and valid checksums,
# and sends GROUP4 to 239.1.2.3:7020, NOTJOINED to 239.9.9.9:7020, NOSOCK to 239.1.2.3:7022, GROUP6 to
# [ff05::4242]:7020 and UNICAST to 10.0.2.15:7020. GROUP4 must reach both 239.1.2.3 sockets, GROUP6 the
# IPv6 one, and nothing else anything; after both drops ("MCAST left") GROUP4 and GROUP6 again reach no
# socket, only UNICAST2; a connected "MCAST done" ends it. No IGMP or MLD is sent (not in this slice;
# nothing on this link could check them). The peer log must end with "mcastpeer: done ok" and the
# kernel lines read "udp: 0 datagrams sent, 2 received, 0 for no socket, 0 unresolved, 0 dropped" and
# "udp: multicast: 4 sent, 2 received (3 copies queued, 0 dropped), 1 for no socket" (a datagram to
# a group no socket joined is dropped uncounted, as the e1000 filter would). IP fragments: for each NIC one
# more boot (onef, the full shell session plus `run lxipc udpfr`, FORGE_BOOT_LXUDPFR) puts that NIC on a
# QEMU stream netdev to tests/os/fragpeer.cud (built here from Cuditor; 10.0.2.98 and fec0::98, which
# answers ARP and Neighbor Solicitation). After the guest's "FRAG ready4" and "FRAG ready6" (from
# 10.0.2.15:7030 and [fec0::15]:7030) the peer first runs step M (next-0246, IPv4 only, an empty table; the proven-source
# reserve of udp.cudi udp_frag_slot on the wire): .97 completes a datagram (so it is proven), starts a second one and
# three spoofed sources start one each, which fills the 4 slots; after 5 s of counted time a fourth spoofed source (.55) completes a
# datagram by reclaiming the oldest slot of an UNPROVEN source, not .97's older one (which then completes: nine datagrams in all);
# four fresh spoofed starts fill the table again and .97 takes one of their slots at once (the reserve); the guest must get all
# nine in order, nothing else, and sends "FRAG mdone". Step T follows (the fragment timeout): a first fragment from .56, 35 s of
# counted time, its second fragment twice (the kernel dropped the slot as incomplete after 30 s, so nothing completes; the
# repeat is an overlap, which frees the slot) and a plain "FRAG synct", the only datagram the guest gets, after which the guest sends "FRAG tdone". Then the peer sends, per family, fragmented UDP to port 7030: 400
# bytes in 3 fragments in order, the same reversed, two interleaved 300-byte datagrams, a 600-byte one
# (too big), an overlapping set and one missing its middle fragment, then a plain sync datagram (the IPv6 batch
# only after the guest's "FRAG got4": each batch of 19 frames fits the e1000 receive ring, whose overrun
# QEMU drops); each socket must get exactly the four complete datagrams and the sync, and a "FRAG done"
# ends it. The peer log must end with "fragpeer: done ok" and the kernel lines read "udp: 6 datagrams sent, 24 received,
# 0 for no socket, 0 unresolved, 0 dropped" and "udp: fragments: 71 received, 21 datagrams reassembled,
# 2 too big, 3 overlapping, 0 table full, 3 incomplete, 4 source limit, 1 evicted, 1 reserve" (step M's one eviction and one
# reserve takeover, step T's one expiry and one overlap; the missing-middle ones, at the end of the
# session; step L of fragpeer.cud: after the sync a 2-fragment datagram from .98 takes its second slot, both fragments of a
# further one are dropped as source limit, the first completes, and a 2-fragment datagram from .97 is delivered). Fragments are never sent on a slirp boot. ICMP errors: for each NIC one more boot (onei, FORGE_BOOT_LXICMP,
# `run lxipc udpicmp`) puts that NIC on a stream netdev to tests/os/icmppeer.cud (10.0.2.98 and fec0::98), which
# answers every guest datagram to port 7050 + k and each connect's first TCP SYN to port 7060 + k (a SYN for a
# step once the guest has moved on is a FAIL; a retransmit before that is logged, not answered) with a crafted ICMP / ICMPv6
# error quoting it (net unreachable, host unreachable, time exceeded, fragmentation needed / packet too big,
# administratively prohibited, port unreachable, a net unreachable with a wrong sequence number), as the
# header of icmppeer.cud and the `udpicmp` section of examples/user/lxipc.cud describe. Connected UDP sockets
# keep only EMSGSIZE and the prohibited error, a TCP connect in SYN_SENT fails with the error. The peer log
# must end with "icmppeer: done ok" and the kernel lines read "udp: 15 datagrams sent, 14 received, 0 for no
# socket, 0 unresolved, 0 dropped", "udp: ICMP errors (not port unreachable): 4 kept for a connected socket, 6
# soft (ignored), 4 hard for an unconnected socket (ignored), 0 for no socket" and "tcp: ICMP errors: 8 failed a
# connect (SYN_SENT), 2 fragmentation needed (ignored), 2 wrong sequence number (ignored), 0 for no connection
# in SYN_SENT (ignored)". Sending ICMP port unreachable: for each NIC one more boot (oneu, FORGE_BOOT_LXICMPOUT,
# `run lxipc udpur`) puts that NIC on a stream netdev to tests/os/unreachpeer.cud (10.0.2.98 and fec0::98). After
# "UR ready4" / "UR ready6" from 10.0.2.15:7070 and [fec0::15]:7080 the peer first sends "UR none4" / "UR none6"
# to ports 7071 and 7081 (no socket: the kernel sends ICMP type 3 code 3 / ICMPv6 type 1 code 4 quoting the
# datagram), then the bad-source step (11 datagrams to those closed ports from sources an ICMP error must never go
# to: IPv4 0.0.0.0, 127.0.0.1, 224.0.0.1, 240.0.0.1, 255.255.255.255, 10.0.2.255 and, in a frame from ff:ff:ff:ff:ff:ff,
# 10.0.2.98; IPv6 ::, ::1, ff02::1 and, in a frame from 33:33:00:00:00:98, fec0::98: the kernel sends no ICMP error of
# any kind, checked after an ARP round trip; then one more datagram from 10.0.2.98 / fec0::98 to each port still gets
# its reply), then the options step (two datagrams from 10.0.2.98 with IPv4 options, IHL 6 and 15: each ICMP port
# unreachable must quote exactly IHL x 4 + 8 bytes, 32 and 68, byte for byte as sent, RFC 792; every IPv4 ICMP error
# the peer sees must quote its quoted header's IHL x 4 + 8), then a rate-limit burst from 10.0.2.96 and fec0::96 (8 datagrams to the closed port: exactly 6 replies,
# then 1 after the timeout, Linux's per-destination limit: burst 6, 1000 ms for IPv4, 100 ms for IPv6; each count ends
# at the guest's reply to an ARP request sent after the datagrams, not after a fixed wait) and only
# then "UR have4" / "UR have6" to those bound sockets (delivered, no ICMP; have is also the signal that the ICMP
# probes finished, so the stream is still up). "UR done" ends it. The peer log must end with "unreachpeer: done ok"
# and the kernel lines read "udp: ICMP error rate limit self-test OK: per-destination burst 6" (every boot's
# self-test, kdbg_icmp_rl: the host-wide bucket and the table are checked there with injected time), "udp: ICMP
# error bad-source self-test OK: IPv4 0/8" (kdbg_icmp_badsrc: the ranges, the source MAC test and the order, a bad
# source takes no credit), "udp: 3 datagrams sent, 2 received, 35 for no socket, 0 unresolved, 0 dropped" (2 + 11 +
# 2 + 2 + 18 datagrams to closed ports) and "udp: 20 port unreachable sent, 4 rate-limited, 11 bad source" (the bad-source
# count appears only when nonzero). One result line, os/lxtcp.
# Close during EINPROGRESS, the abandon RST on the wire (kernel tcp.cudi tcp_abandon_l; item 9 leftover, Forge
# Strategist item 6, 0.24.1). For each NIC a boot (onea) puts that NIC on a QEMU stream netdev to the new host
# peer tests/os/abandonpeer.cud (10.0.2.98 and fec0::98, the guest's whole network), which never answers a SYN.
# `run lxipc tcpab` (FORGE_BOOT_LXAB in tests/os/boot.cud), per family: a non-blocking connect to the peer's
# port 7090 returns EINPROGRESS; once the peer has seen the SYN it tells the guest ("SYN seen", UDP), and the
# guest closes the connecting socket while the handshake is in progress, then sends "closed" (UDP). The peer
# requires, in wire order, the SYN, then RST|ACK for the same 4-tuple with seq = SND.NXT = ISN + 1 and ack = 0
# (RFC 793: abort in SYN-SENT), then "closed". The close only queues that RST (tcp_abandon_l, rq_lock); the
# worker, the NIC's only user, sends it (tcp_ab_drain) before the guest's later "closed" datagram; the boot must
# print the boot self-test lines "tcp: abandon RST self-test OK: ..." (kdebug.cudi kdbg_tcp_abandon) and "tcp: stale-segment self-test OK: ..." (kdbg_tcp_stale, next-0243: a segment for a Tcb a close freed is dropped) and "tcp: ARP-to-SYN self-test OK: ..." (kdbg_tcp_arp: the MAC moves only the Tcb that waits for that hop) and "tcp: TIME_WAIT slot index self-test OK: ..." (kdbg_tw_ix_test: every Tcb slot has its own index in the TIME_WAIT clocks) and "udp: fragment table self-test OK: ..." (kdbg_udp_frag_table: a full fragment table reclaims its oldest slot once it is 1 s old) and "udp: fragment reserve self-test OK: ..." (kdbg_udp_frag_reserve, next-0246: a source that completed a reassembly keeps a reserve that the oldest-slot reclaim cannot starve) and "tcp: SYN-RCVD reap self-test OK: ..." (kdbg_tcp_synrcvd_reap, next-0245: a SYN at a cap drops the listener's expired handshakes first and is accepted) and at
# session end "tcp: close during a connect: 2 abandon RSTs queued, 2 sent by the worker, 0 dropped (queue full)".
# The same boots also run SO_REUSEADDR across two sandboxes (next-0243, test only; no frame is sent): `run lxipc reuse a &`
# binds 10.0.2.15:7301 and [fec0::15]:7302 with SO_REUSEADDR and holds them, `run lxipc reuse b` (typed once a's holding
# line is on the console) must get EADDRINUSE for a bind of the same address and port with SO_REUSEADDR, over IPv4 and IPv6
# (also without it, and from the other family: the NIC port space is one), bind free ports with SO_REUSEADDR, and succeed
# on 7301 and 7302 once a has closed; the boot must print "lxipc: reuse a PASS (" and "lxipc: reuse b PASS (".
# Invoked from tests/os/run.sh after the ISO and vdisk exist:
#   bash tests/os/lxtcp.sh $B $L $Q $VD
B=$1; L=$2; shift 2
ISO=build/kernel/forge.iso
[ -x "$B" ] && [ -f "$ISO" ] || { echo "FAIL os/lxtcp (need boot harness and $ISO)"; exit 0; }
P6=$L/tcp6peer
build/cudc tests/os/tcp6peer.cud $L/tcp6peer.s && build/fas -o $L/tcp6peer.o $L/tcp6peer.s && build/fld --base 0x100000000000 -o $P6 $L/tcp6peer.o || { echo "FAIL os/lxtcp (tcp6peer build)"; exit 0; }
T=$(mktemp -d /tmp/forge-lxtcp.XXXXXX)
trap 'rm -rf $T' EXIT
PI=$T/tcpinpeer
build/cudc tests/os/tcpinpeer.cud $L/tcpinpeer.s && build/fas -o $L/tcpinpeer.o $L/tcpinpeer.s && build/fld --base 0x100000000000 -o $PI $L/tcpinpeer.o || { echo "FAIL os/lxtcp (tcpinpeer build)"; exit 0; }
PI6=$T/tcpin6peer
build/cudc tests/os/tcpin6peer.cud $L/tcpin6peer.s && build/fas -o $L/tcpin6peer.o $L/tcpin6peer.s && build/fld --base 0x100000000000 -o $PI6 $L/tcpin6peer.o || { echo "FAIL os/lxtcp (tcpin6peer build)"; exit 0; }
PM=$T/mcastpeer
build/cudc tests/os/mcastpeer.cud $L/mcastpeer.s && build/fas -o $L/mcastpeer.o $L/mcastpeer.s && build/fld --base 0x100000000000 -o $PM $L/mcastpeer.o || { echo "FAIL os/lxtcp (mcastpeer build)"; exit 0; }
PF=$T/fragpeer
build/cudc tests/os/fragpeer.cud $L/fragpeer.s && build/fas -o $L/fragpeer.o $L/fragpeer.s && build/fld --base 0x100000000000 -o $PF $L/fragpeer.o || { echo "FAIL os/lxtcp (fragpeer build)"; exit 0; }
PIC=$T/icmppeer
build/cudc tests/os/icmppeer.cud $L/icmppeer.s && build/fas -o $L/icmppeer.o $L/icmppeer.s && build/fld --base 0x100000000000 -o $PIC $L/icmppeer.o || { echo "FAIL os/lxtcp (icmppeer build)"; exit 0; }
PUR=$T/unreachpeer
build/cudc tests/os/unreachpeer.cud $L/unreachpeer.s && build/fas -o $L/unreachpeer.o $L/unreachpeer.s && build/fld --base 0x100000000000 -o $PUR $L/unreachpeer.o || { echo "FAIL os/lxtcp (unreachpeer build)"; exit 0; }
PAB=$T/abandonpeer
build/cudc tests/os/abandonpeer.cud $L/abandonpeer.s && build/fas -o $L/abandonpeer.o $L/abandonpeer.s && build/fld --base 0x100000000000 -o $PAB $L/abandonpeer.o || { echo "FAIL os/lxtcp (abandonpeer build)"; exit 0; }
PB=$T/bcastpeer
build/cudc tests/os/bcastpeer.cud $L/bcastpeer.s && build/fas -o $L/bcastpeer.o $L/bcastpeer.s && build/fld --base 0x100000000000 -o $PB $L/bcastpeer.o || { echo "FAIL os/lxtcp (bcastpeer build)"; exit 0; }
PU=$T/udppeer
build/cudc tests/os/udppeer.cud $L/udppeer.s && build/fas -o $L/udppeer.o $L/udppeer.s && build/fld --base 0x100000000000 -o $PU $L/udppeer.o || { echo "FAIL os/lxtcp (udppeer build)"; exit 0; }
PR=$T/rstpeer
build/cudc tests/os/rstpeer.cud $L/rstpeer.s && build/fas -o $L/rstpeer.o $L/rstpeer.s && build/fld --base 0x100000000000 -o $PR $L/rstpeer.o || { echo "FAIL os/lxtcp (rstpeer build)"; exit 0; }
for i in $(seq 0 399); do printf 'tcp %03d incudela forge stream\n' $i; done > $T/want
# TIME_WAIT (tcp.cudi): the default 2 MSL is 60 s (TCP_TW_MS), too long to wait out here, so the slirp
# boots (one) use an ISO copy whose GRUB command line adds incudela.tcp_tw_ms=3000 (3 s); the
# stream-netdev boots (one6) keep the plain ISO and the 60 s default
cp -r build/kernel/iso $T/iso
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.tcp_tw_ms=3000|' $T/iso/boot/grub/grub.cfg
grep -q 'multiboot2 /boot/kernel.elf incudela.tcp_tw_ms=3000$' $T/iso/boot/grub/grub.cfg && env -u SOURCE_DATE_EPOCH grub-mkrescue -o $T/tw.iso $T/iso >/dev/null 2>&1 || { echo "FAIL os/lxtcp (TIME_WAIT ISO copy)"; exit 0; }
head -c 12000 $T/want > $T/wantin
printf 'tcp %03d incudela forge stream\n' 0 >> $T/want
FB=${FORGE_BOOT_LXTCP_FB:-"back == front^KERNEL OK"}
one() {
  # one() DEVICE NAME: boot with that NIC; prints nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  : > $T/got-$_nm
  : > $T/got6-$_nm
  $P6 $T/got6-$_nm $T/port6-$_nm 3 > $L/lxtcp-$_nm-peer6.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/port6-$_nm ] && break; sleep 0.1; done
  _p6=$(cat $T/port6-$_nm 2>/dev/null)
  if [ -z "$_p6" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: IPv6 host peer did not start ($(cat $L/lxtcp-$_nm-peer6.out))"
    return
  fi
  : > $T/gotin-$_nm
  : > $T/login-$_nm
  rm -f $T/portin-$_nm
  $PI port $T/portin-$_nm
  _hp=$(cat $T/portin-$_nm 2>/dev/null)
  if [ -z "$_hp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: no free host port for the inbound hostfwd"
    return
  fi
  # UDP: tests/os/udppeer.cud on 127.0.0.1:_pu and [::1]:_pu (fd 1 and fd 3 keep the IPv4 and IPv6
  # copies), with _hu free for the udp hostfwd to 10.0.2.15:7001
  : > $T/gotu4-$_nm
  : > $T/gotu6-$_nm
  : > $T/logu-$_nm
  rm -f $T/portu-$_nm
  $PU > $T/gotu4-$_nm 3> $T/gotu6-$_nm 4> $T/portu-$_nm 2> $T/logu-$_nm &
  _up=$!
  for _i in $(seq 1 50); do [ -s $T/portu-$_nm ] && break; sleep 0.1; done
  read -r _pu _hu _cu < $T/portu-$_nm 2>/dev/null
  if [ -z "$_pu" ] || [ -z "$_hu" ] || [ -z "$_cu" ]; then
    kill $_pp $_up 2>/dev/null; wait $_pp $_up 2>/dev/null
    echo "$_nm: UDP host peer did not start ($(cat $T/logu-$_nm))"
    return
  fi
  # RST peer: IPv6 listen on [::1] (fd 4 gets the port); IPv4 is the 7779 guestfwd below
  rm -f $T/portr-$_nm
  : > $T/logr-$_nm
  $PR 4> $T/portr-$_nm 2> $T/logr-$_nm &
  _rp=$!
  for _i in $(seq 1 50); do [ -s $T/portr-$_nm ] && break; sleep 0.1; done
  _pr=$(tr -d '\n' < $T/portr-$_nm 2>/dev/null)
  if [ -z "$_pr" ]; then
    kill $_pp $_up $_rp 2>/dev/null; wait $_pp $_up $_rp 2>/dev/null
    echo "$_nm: RST IPv6 host peer did not start ($(cat $T/logr-$_nm))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET SOCK_STREAM off-machine connect: no /net grant -> EACCES, no ARP reply -> EHOSTUNREACH|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|denied connect /net: not in its manifest|lxipc: tcp: no /net grant -> EACCES| -> 10.0.2.99:7777 connect failed: EHOSTUNREACH (no ARP reply)| -> 10.0.2.2:1 connect failed: ECONNREFUSED (RST)|lxipc: tcp: no ARP reply -> EHOSTUNREACH, RST -> ECONNREFUSED| -> 10.0.2.100:7777 established over $_nm (handshake |lxipc: tcp: 10.0.2.15:|-> 10.0.2.100:7777, 12000 bytes echoed by the host peer, identical|lxipc: tcp: shutdown(SHUT_WR) sent FIN, peer FIN read as EOF, close|lxipc: tcp: TIME_WAIT held 10.0.2.15:| (bind EADDRINUSE, SO_REUSEADDR bind ok, same 4-tuple connect EADDRNOTAVAIL), free again |lxipc: tcp: second connection echoed 30 bytes, close sent FIN|lxipc: tcp: nonblocking connect EINPROGRESS, EALREADY, EHOSTUNREACH and ECONNREFUSED via SO_ERROR|lxipc: tcp: peer RST -> POLLERR, then ECONNRESET once each from read, write and SO_ERROR|lxipc: tcp PASS (|lxipc: tcp6: no /net grant -> EACCES| -> [fec0::99]:$_p6 connect failed: EHOSTUNREACH (no neighbor advertisement)| -> [fec0::2]:1 connect failed: ECONNREFUSED (RST)|lxipc: tcp6: no neighbor advertisement -> EHOSTUNREACH, RST -> ECONNREFUSED|tcp: [fec0::15]:| -> [fec0::2]:$_p6 established over $_nm (handshake |-> [fec0::2]:$_p6, 12000 bytes echoed by the host peer, identical|lxipc: tcp6: shutdown(SHUT_WR) sent FIN, peer FIN read as EOF, close|lxipc: tcp6: TIME_WAIT held [fec0::15]:|lxipc: tcp6: second connection echoed 30 bytes, close sent FIN|lxipc: tcp6: nonblocking connect EINPROGRESS, EALREADY, EHOSTUNREACH and ECONNREFUSED via SO_ERROR|lxipc: tcp6: peer RST -> POLLERR, then ECONNRESET once each from read, write and SO_ERROR|lxipc: tcp6 PASS (|lxipc: tcp2 a established local port |lxipc: tcp2 b established local port |lxipc: tcp2 a PASS (|lxipc: tcp2 b PASS (|lxipc: tcpin: no /net grant -> bind 10.0.2.15 EACCES|denied bind /net: not in its manifest|tcp: 10.0.2.15:7001 <- 10.0.2.2:| SYN refused (RST): no listener|lxipc: tcpin: INADDR_ANY listener is loopback only, a SYN from the wire is refused (RST)| accepted over $_nm (handshake |lxipc: tcpin: 10.0.2.15:7001 <- 10.0.2.2:|, 12000 bytes in and echoed, identical| SYN refused (RST): backlog full|lxipc: tcpin: backlog 1 full -> second SYN refused (RST), queued connection accepted|lxipc: tcpin PASS (|denied sendto /net: not in its manifest|lxipc: udp: no /net grant -> EACCES|lxipc: udp: 10.0.2.15:| -> 10.0.2.2:$_pu, 24 datagrams (12000 bytes) echoed by the host peer, identical|lxipc: udp: SO_REUSEADDR twin connected to 10.0.2.2:$_cu on the same port got none of them|lxipc: udp: SO_REUSEADDR: 10.0.2.15:| shared by two sockets and the other family; without SO_REUSEADDR on either side -> EADDRINUSE|lxipc: udp: connect: 10.0.2.15:| -> 10.0.2.2:$_pu, 30 bytes written and the echo read|lxipc: udp: SO_REUSEADDR: 10.0.2.15:| connected socket got the echo, not the newer unconnected twin|lxipc: udp: inbound: 10.0.2.15:7001 <- 10.0.2.2:|, 500 bytes in and echoed, the host peer confirmed|lxipc: udp: SO_REUSEADDR: the newest of two unconnected sockets on 7001 got it|lxipc: udp: 127.0.0.1-bound -> ENETUNREACH (broadcast too, with SO_BROADCAST), broadcast without SO_BROADCAST -> EACCES, port 0 -> EINVAL, 513 bytes -> EMSGSIZE|lxipc: udp: port unreachable from 10.0.2.2:$_cu: connected -> POLLERR, then ECONNREFUSED once each from read, write and SO_ERROR; unconnected -> ignored|lxipc: udp: SO_BROADCAST: 10.0.2.15:| -> 255.255.255.255:$_pu, 13 bytes (slirp hands the limited broadcast to the host peer)|lxipc: udp6: no /net grant -> EACCES|lxipc: udp6: [fec0::15]:| -> [fec0::2]:$_pu, 24 datagrams (12000 bytes) echoed by the host peer, identical|lxipc: udp6: SO_REUSEADDR twin connected to [fec0::2]:$_cu on the same port got none of them|lxipc: udp6: SO_REUSEADDR: [fec0::15]:| shared by two sockets and the other family; without SO_REUSEADDR on either side -> EADDRINUSE|lxipc: udp6: connect: [fec0::15]:| -> [fec0::2]:$_pu, 30 bytes written and the echo read|lxipc: udp6: SO_REUSEADDR: [fec0::15]:| connected socket got the echo, not the newer unconnected twin|lxipc: udp6: ::1 and fe80::1 -> ENETUNREACH, port 0 -> EINVAL, 513 bytes -> EMSGSIZE|lxipc: udp6: port unreachable from [fec0::2]:$_cu: connected -> POLLERR, then ECONNREFUSED once each from read, write and SO_ERROR; unconnected -> ignored|lxipc: udp PASS (|tcp: TIME_WAIT 3000 ms: |udp: 60 datagrams sent, 52 received, 0 for no socket, 0 unresolved, 0 dropped|udp: 8 port unreachable: 6 to a connected socket (ECONNREFUSED), 2 ignored (not connected to that peer), 0 for no socket|udp: IPv4 broadcast: 1 sent, 0 received (0 copies queued, 0 dropped), 0 for no socket|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit |sock: TCP poll self-test OK: peer RST -> POLLERR and POLLHUP (24) with the wire end held or released, after a peer FIN too"
  # speed-0255: a free host UDP port forwarded to guest port 7; the harness (FORGE_BOOT_UDPECHO) sends one
  # datagram each time the NIC prints "UDP echo: listening", so the 20 s echo wait ends on the datagram
  _ue=$(python3 -c 'import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
  _out=$(FORGE_BOOT_UDPECHO=$_ue FORGE_BOOT_LXTCP=1 FORGE_BOOT_LXTCP6="$_p6 $_pr" FORGE_BOOT_LXUDP="$_pu $_cu" $B lxtcp-$_nm $L/lxtcp-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "user,id=tn,guestfwd=tcp:10.0.2.100:7777-cmd:tee -a $T/got-$_nm,guestfwd=tcp:10.0.2.100:7778-cmd:$PI $T/gotin-$_nm $T/login-$_nm $_hp,guestfwd=tcp:10.0.2.100:7779-cmd:$PR,hostfwd=tcp:127.0.0.1:$_hp-10.0.2.15:7001,hostfwd=udp:127.0.0.1:$_hu-10.0.2.15:7001,hostfwd=udp:127.0.0.1:$_ue-:7" -device $_dev,netdev=tn \
    -boot d -cdrom $T/tw.iso 2>&1) || true
  kill $_pp $_up $_rp 2>/dev/null; wait $_pp $_up $_rp 2>/dev/null
  echo "$_out" >$L/lxtcp-$_nm-boot.out
  cp $T/got-$_nm $L/lxtcp-$_nm-got.bin 2>/dev/null || true
  cp $T/got6-$_nm $L/lxtcp-$_nm-got6.bin 2>/dev/null || true
  cp $T/gotin-$_nm $L/lxtcp-$_nm-gotin.bin 2>/dev/null || true
  cp $T/login-$_nm $L/lxtcp-$_nm-tcpinpeer.log 2>/dev/null || true
  cp $T/gotu4-$_nm $L/lxtcp-$_nm-gotu4.bin 2>/dev/null || true
  cp $T/gotu6-$_nm $L/lxtcp-$_nm-gotu6.bin 2>/dev/null || true
  cp $T/logu-$_nm $L/lxtcp-$_nm-udppeer.log 2>/dev/null || true
  cp $T/logr-$_nm $L/lxtcp-$_nm-rstpeer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcp-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcp-$_nm.log /workspace/forge-logs/lxtcp-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcp-$_nm-boot.out /workspace/forge-logs/lxtcp-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    echo "$_nm boot [$_out]"
    return
  fi
  if ! head -c 12030 $T/got-$_nm | cmp -s - $T/want; then
    echo "$_nm: host peer first 12030 bytes are not the 12030 the guest sent ($(wc -c < $T/got-$_nm) total)"
  fi
  if ! cmp -s $T/got6-$_nm $T/want; then
    echo "$_nm: IPv6 host peer received $(wc -c < $T/got6-$_nm) bytes, not the 12030 the guest sent"
  fi
  if ! cmp -s $T/gotin-$_nm $T/wantin; then
    echo "$_nm: inbound host peer got $(wc -c < $T/gotin-$_nm) bytes back, not the 12000 it sent"
  fi
  if ! cmp -s $T/gotu4-$_nm $T/want; then
    echo "$_nm: UDP host peer (IPv4) kept $(wc -c < $T/gotu4-$_nm) bytes, not the 12030 the guest sent"
  fi
  if ! cmp -s $T/gotu6-$_nm $T/want; then
    echo "$_nm: UDP host peer (IPv6) kept $(wc -c < $T/gotu6-$_nm) bytes, not the 12030 the guest sent"
  fi
  # exactly the inbound ok, then the limited broadcast (sent after every IPv4 unicast check)
  if [ "$(cat $T/logu-$_nm)" != "udppeer: inbound ok
udppeer: limited broadcast seen" ]; then
    echo "$_nm: UDP host peer log is not exactly one inbound ok and one limited broadcast seen ($(tr '\n' ' ' < $T/logu-$_nm))"
  fi
  _na=$(grep -c "rstpeer: aborted connection" $T/logr-$_nm 2>/dev/null || true)
  if [ "$_na" != 3 ]; then
    echo "$_nm: IPv6 RST peer aborted $_na connections, not 3 ($(tr '\n' ' ' < $T/logr-$_nm))"
  fi
  if ! grep -q "TCP2A/" $T/got-$_nm || ! grep -q "TCP2B/" $T/got-$_nm; then
    echo "$_nm: host peer missing two-sandbox payloads (TCP2A/ and TCP2B/)"
  fi
  _pa=$(grep -oE "lxipc: tcp2 a established local port [0-9]+" $L/lxtcp-$_nm.log | awk "{print \$NF}" | tail -n 1)
  _pb=$(grep -oE "lxipc: tcp2 b established local port [0-9]+" $L/lxtcp-$_nm.log | awk "{print \$NF}" | tail -n 1)
  if [ -z "$_pa" ] || [ -z "$_pb" ]; then
    echo "$_nm: two-sandbox local ports not in the log (a=$_pa b=$_pb)"
  elif [ "$_pa" = "$_pb" ]; then
    echo "$_nm: two sandboxes got the same local port $_pa"
  fi
  # the SYN-RCVD caps never refuse this boot's legitimate passive opens (tcpin), and no line says so
  if grep -qE "SYN-RCVD caps: |handshakes in progress (on this listener|in total)|last free connection kept for connect" $L/lxtcp-$_nm.log; then
    echo "$_nm: a SYN-RCVD cap refused a SYN on the slirp boot"
  fi
  # the session-end TIME_WAIT summary: tcp and tcp6 each closed three connections first (at
  # least 6 entered), the two tw_check connections were waited out (at least 2 expired), and
  # every Tcb that entered TIME_WAIT left it (entered = expired + recycled + dropped)
  _tw=$(grep -oE "tcp: TIME_WAIT 3000 ms: [0-9]+ entered, [0-9]+ expired, [0-9]+ recycled, [0-9]+ dropped at the end of the session" $L/lxtcp-$_nm.log | tail -n 1)
  if [ -z "$_tw" ]; then
    echo "$_nm: no TIME_WAIT summary line in the log"
  else
    set -- $(echo "$_tw" | grep -oE "[0-9]+ (entered|expired|recycled|dropped)" | awk "{print \$1}")
    if [ "$1" -lt 6 ] || [ "$2" -lt 2 ] || [ "$1" -ne $(( $2 + $3 + $4 )) ]; then
      echo "$_nm: TIME_WAIT summary out of bounds ($_tw)"
    fi
  fi
}
peer_retry() {
  # peer_retry TAG NAME FLAG PEER DEVICE [QEMU args]: the informational retry after a first boot (one6, onef,
  # and since the gate-0242 follow-up onei, oneb) ended in a HANG, with a FRESH host peer on a new port. boot.cud's own retry reran the same QEMU arguments,
  # so it reached the first boot's peer, which had already exited: a guaranteed FAIL that said nothing (inv312).
  # Prints one bracketed note for the failure text. The first boot's verdict stands: its caller still fails the
  # test (a HANG always fails); the retry only says whether the boot works with a live peer.
  _tg=$1; _rn=$2; _fl=$3; _pb=$4; _rd=$5; shift 5
  _rf=$T/retry-$_tg-$_rn
  rm -f $_rf.port; : > $_rf.log; : > $_rf.got
  if [ "$_tg" = lxtcp6in ]; then
    $_pb $_rf.port $_rf.got $_rf.log > $_rf.peer.out 2>&1 &
  else
    $_pb $_rf.port $_rf.log > $_rf.peer.out 2>&1 &
  fi
  _rp=$!
  for _i in $(seq 1 50); do [ -s $_rf.port ] && break; sleep 0.1; done
  _rs=$(cat $_rf.port 2>/dev/null)
  if [ -z "$_rs" ]; then
    kill $_rp 2>/dev/null; wait $_rp 2>/dev/null
    echo "[informational retry with a fresh peer: the peer did not start; a HANG always fails]"
    return
  fi
  _ro=$(env FORGE_BOOT_NO_RETRY=1 $_fl=1 $B $_tg-$_rn-retry $L/$_tg-$_rn-retry.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_rs" -device $_rd,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  for _i in $(seq 1 50); do kill -0 $_rp 2>/dev/null || break; sleep 0.1; done
  kill $_rp 2>/dev/null; wait $_rp 2>/dev/null
  cp $_rf.log $L/$_tg-$_rn-retry-peer.log 2>/dev/null || true
  _rv=FAIL
  _rk="fragpeer: done ok"
  [ "$_tg" = lxtcp6in ] && _rk="tcpin6peer: done ok"
  [ "$_tg" = lxtcpic ] && _rk="icmppeer: done ok"
  [ "$_tg" = lxtcpbc ] && _rk="bcastpeer: done ok"
  if echo "$_ro" | grep -q "^PASS os/$_tg-$_rn-retry " && [ "$(tail -n 1 $_rf.log 2>/dev/null)" = "$_rk" ]; then
    _rv=PASS
  fi
  echo "[informational retry with a fresh peer: $_rv ($(echo "$_ro" | grep -E '^(PASS|FAIL) os/' | tail -n 1 | cut -c1-200); peer $(tail -n 1 $_rf.log 2>/dev/null)); a HANG always fails, the first boot's verdict stands]"
}
one6() {
  # one6() DEVICE NAME: the inbound-IPv6 boot on a stream netdev to tcpin6peer; prints
  # nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/port6in-$_nm
  : > $T/got6in-$_nm
  : > $T/log6in-$_nm
  $PI6 $T/port6in-$_nm $T/got6in-$_nm $T/log6in-$_nm > $L/lxtcp6in-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/port6in-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/port6in-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: inbound IPv6 host peer did not start ($(cat $L/lxtcp6in-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|denied bind /net: not in its manifest|lxipc: tcpin6: no /net grant -> bind [fec0::15] EACCES|lxipc: tcpin6: listening on [fec0::15]:7001, :7003 (backlog 1) and :7004| -> [fec0::98]:7000 connect failed: ECONNREFUSED (RST)|tcp: [fec0::15]:7001 <- [fec0::98]:40001 accepted over $_nm (handshake |tcp: [fec0::15]:7002 <- [fec0::98]:40002 SYN refused (RST): no listener|lxipc: tcpin6: [fec0::15]:7001 <- [fec0::98]:40001, 12000 bytes in and echoed, identical|tcp: [fec0::15]:7003 <- [fec0::98]:40003 accepted over $_nm (handshake |tcp: [fec0::15]:7003 <- [fec0::98]:40004 SYN refused (RST): backlog full|tcp: [fec0::15]:7004 <- [fec0::98]:40005 accepted over $_nm (handshake |lxipc: tcpin6: backlog 1 full -> second SYN refused (RST), queued connection accepted|lxipc: tcpin6: udp: [fec0::15]:7001 <- [fec0::97]:40010 (a new neighbor), 500 bytes in and echoed, IN6 ok|lxipc: tcpin6: udp: SO_REUSEADDR: the newest of two sockets on [fec0::15]:7001 got it|udp: 1 datagrams sent, 4 received, 0 for no socket, 0 unresolved, 0 dropped|lxipc: tcpin6 PASS (|tcp: SYN-RCVD cap self-test OK: 2 handshakes per listener, 2 in total|tcp: SYN-RCVD RST self-test OK: RFC 5961: RST at RCV.NXT resets, in window challenge ACK, outside ignored (wrap tested)|tcp: ESTABLISHED RST self-test OK: RFC 5961: RST at RCV.NXT resets, in window challenge ACK, outside ignored, zero window only RCV.NXT (wrap tested)|tcp: RFC 5961 RST check: 2 challenge ACKs for a RST in the window, 2 RSTs outside the window ignored|tcp: ESTABLISHED SYN self-test OK: RFC 5961 section 4: a SYN at, in, before or outside the window draws a challenge ACK, never a reset; RST+SYN is a RST first (wrap tested)|tcp: RFC 5961 SYN check: |tcp: keyed ISN self-test OK: RFC 6528: ISN = 4 us clock + SHA-256 of the boot key and the 4-tuple; known answers IPv4 and IPv6, the key, the family and every tuple field change it, the clock moves it on|tcp: ISN key set at boot from 256 TSC jitter samples and |lxipc: synflood: listening on [fec0::15]:7005 and :7006 (backlog 8), ready signal sent| -> [fec0::98]:7009 connect failed: ECONNREFUSED (RST)| -> [fec0::98]:7012 connect failed: ECONNREFUSED (RST)|lxipc: syncon: waiting for the flood|tcp: [fec0::15]:7005 <- [fec0::98]:40022 SYN refused (RST): 2 handshakes in progress on this listener|tcp: [fec0::15]:7006 <- [fec0::98]:40023 SYN refused (RST): 2 handshakes in progress in total|tcp: [fec0::15]:7006 <- [fec0::98]:40024 SYN refused (RST): 2 handshakes in progress in total| -> [fec0::98]:7010 established over $_nm (handshake | -> [fec0::98]:7010 connected from another sandbox while the flood held the SYN-RCVD caps, 11 bytes sent, peer FIN read as EOF|lxipc: syncon PASS (|lxipc: synflood: flood over, no flooded handshake was accepted|lxipc: synflood PASS (|tcp: SYN-RCVD caps: 2 SYNs refused on a listener with 2 handshakes in progress, 2 with 2 in progress in total, 0 to keep the last free Tcb or Sock for connect|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_LXTCPIN6=1 $B lxtcp6in-$_nm $L/lxtcp6in-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  if echo "$_out" | grep -q "HANG: killed after"; then
    _out="$_out $(peer_retry lxtcp6in $_nm FORGE_BOOT_LXTCPIN6 $PI6 "$_dev" "$@")"
  fi
  echo "$_out" >$L/lxtcp6in-$_nm-boot.out
  cp $T/got6in-$_nm $L/lxtcp6in-$_nm-got.bin 2>/dev/null || true
  cp $T/log6in-$_nm $L/lxtcp6in-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcp6in-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcp6in-$_nm.log /workspace/forge-logs/lxtcp6in-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcp6in-$_nm-boot.out /workspace/forge-logs/lxtcp6in-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/log6in-$_nm /workspace/forge-logs/lxtcp6in-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm in6 boot [$_out] peer [$(tail -n 1 $T/log6in-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/log6in-$_nm 2>/dev/null)" != "tcpin6peer: done ok" ]; then
    echo "$_nm: inbound IPv6 host peer did not finish clean ($(tail -n 1 $T/log6in-$_nm 2>/dev/null))"
  fi
  if ! grep -q "^tcpin6peer: U 500 bytes \[fec0::97\]:40010 -> \[fec0::15\]:7001 echoed back after [1-9][0-9]* NS for fec0::97, IN6 ok sent$" $T/log6in-$_nm; then
    echo "$_nm: inbound IPv6 UDP: the host peer did not log its step U echo"
  fi
  if ! cmp -s $T/got6in-$_nm $T/wantin; then
    echo "$_nm: inbound IPv6 host peer got $(wc -c < $T/got6in-$_nm) bytes back, not the 12000 it sent"
  fi
  # step F, the SYN flood: every peer step logged, and no flooded handshake ever completed on 7005 / 7006
  for _f in "F synfl and syncon ready" "F 2 SYNs to 7005 held (SYN-ACK, never ACKed), the 3rd refused (RST, per listener), a SYN to 7006 refused (RST, in total)" "F syncon established from another sandbox during the flood, SYNCONN ok, FIN both ways" "F after the held handshakes timed out a SYN to 7005 got a SYN-ACK again (then our RST)" "F FLOOD done sent"; do
    grep -qF "tcpin6peer: $_f" $T/log6in-$_nm || echo "$_nm: SYN flood: the host peer did not log \"$_f\""
  done
  if grep -qE "tcp: \[fec0::15\]:700[56] <- .* accepted over" $L/lxtcp6in-$_nm.log; then
    echo "$_nm: SYN flood: a flooded handshake on 7005 / 7006 was accepted"
  fi
  _sc=$(grep -c "SYN refused (RST): 2 handshakes in progress" $L/lxtcp6in-$_nm.log)
  if [ "$_sc" -ne 4 ]; then
    echo "$_nm: SYN flood: $_sc cap refusal lines, not 4 (F3, F4, F5 and step G's third SYN to 7006)"
  fi
  # step G, RFC 5961 RST check in SYN-RCVD: both peer lines
  for _f in "G RST in the window: challenge ACK; RST outside the window: no answer; both handshakes still held (third SYN refused)" "G RST at RCV.NXT dropped the handshake (a new SYN to 7006 got a SYN-ACK)"; do
    grep -qF "tcpin6peer: $_f" $T/log6in-$_nm || echo "$_nm: RFC 5961 RST check: the host peer did not log \"$_f\""
  done
  # step E, RFC 5961 RST check on an established connection: the peer line
  for _f in "E D established: RST in the window: challenge ACK; RST outside the window: no answer" "E D established: a SYN in the window and a SYN before it: a challenge ACK each, no reset"; do
    grep -qF "tcpin6peer: $_f" $T/log6in-$_nm || echo "$_nm: RFC 5961 RST check (established): the host peer did not log \"$_f\""
  done
  # step H, keyed ISN (RFC 6528): the peer line
  grep -qF "tcpin6peer: H same 4-tuple twice: the second ISN is the first moved on by the clock (keyed ISN, RFC 6528)" $T/log6in-$_nm || echo "$_nm: keyed ISN: the host peer did not log its step H line ($(grep -a 'tcpin6peer: H ' $T/log6in-$_nm | tr '\n' ' '))"
  # RFC 5961 section 4: step E's two SYNs on D drew a challenge ACK each (a retransmitted SYN-ACK on an
  # established connection, e.g. syncon's, counts too, so at least 2)
  _sy=$(grep -oE "tcp: RFC 5961 SYN check: [0-9]+ challenge ACKs for a SYN in a synchronized state, no reset" $L/lxtcp6in-$_nm.log | awk "{print \$6}" | tail -n 1)
  if [ -z "$_sy" ] || [ "$_sy" -lt 2 ]; then
    echo "$_nm: RFC 5961 SYN check: session-end count '$_sy', not at least 2 (step E's two SYNs on D)"
  fi
  if grep -q "last free connection kept for connect" $L/lxtcp6in-$_nm.log; then
    echo "$_nm: SYN flood: a SYN was refused to keep the last free Tcb or Sock (no such refusal is due)"
  fi
}
oneb() {
  # oneb() DEVICE NAME: the IPv4-broadcast boot on a stream netdev to bcastpeer (the guest's whole
  # network: no broadcast to 10.0.2.255 can reach a real network); prints nothing on success, the
  # failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/portbc-$_nm
  : > $T/logbc-$_nm
  $PB $T/portbc-$_nm $T/logbc-$_nm > $L/lxtcpbc-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/portbc-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/portbc-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: broadcast host peer did not start ($(cat $L/lxtcpbc-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|denied bind /net: not in its manifest|lxipc: udpbc: no /net grant -> bind 10.0.2.255 EACCES|lxipc: udpbc: 10.0.2.15:7010, 10.0.2.255:7010 (twice) and 255.255.255.255:7010 bound with SO_REUSEADDR; without it -> EADDRINUSE| -> 10.0.2.255:7011 with SO_BROADCAST (EACCES without it)|lxipc: udpbc: from 10.0.2.98:40010: 10.0.2.255 copied to both 10.0.2.255:7010 sockets, 255.255.255.255 to the 255.255.255.255:7010 socket, the unicast to 10.0.2.15:7010 only|lxipc: udpbc: connected to 10.0.2.255:7011, 10 bytes written|lxipc: udpbc PASS (|udp: 0 datagrams sent, 1 received, 0 for no socket, 0 unresolved, 0 dropped|udp: IPv4 broadcast: 2 sent, 2 received (3 copies queued, 0 dropped), 1 for no socket|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_LXUDPBC=1 $B lxtcpbc-$_nm $L/lxtcpbc-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  if echo "$_out" | grep -q "HANG: killed after"; then
    _out="$_out $(peer_retry lxtcpbc $_nm FORGE_BOOT_LXUDPBC $PB "$_dev" "$@")"
  fi
  echo "$_out" >$L/lxtcpbc-$_nm-boot.out
  cp $T/logbc-$_nm $L/lxtcpbc-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpbc-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpbc-$_nm.log /workspace/forge-logs/lxtcpbc-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpbc-$_nm-boot.out /workspace/forge-logs/lxtcpbc-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logbc-$_nm /workspace/forge-logs/lxtcpbc-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm broadcast boot [$_out] peer [$(tail -n 1 $T/logbc-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logbc-$_nm 2>/dev/null)" != "bcastpeer: done ok" ]; then
    echo "$_nm: broadcast host peer did not finish clean ($(tail -n 1 $T/logbc-$_nm 2>/dev/null))"
  fi
}
onem() {
  # onem() DEVICE NAME: the multicast boot on a stream netdev to mcastpeer (the guest's whole network:
  # no datagram to a group can reach a real network); prints nothing on success, the failure text
  # otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/portmc-$_nm
  : > $T/logmc-$_nm
  $PM $T/portmc-$_nm $T/logmc-$_nm > $L/lxtcpmc-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/portmc-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/portmc-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: multicast host peer did not start ($(cat $L/lxtcpmc-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|denied join /net: not in its manifest|lxipc: udpmc: no /net grant -> IP_ADD_MEMBERSHIP EACCES|lxipc: udpmc: EPROTO (stream), EINVAL (optlen, not a group), ENODEV (interface), EADDRNOTAVAIL (not joined), ENOPROTOOPT (other family), ENOBUFS (9th membership), freed by close|lxipc: udpmc: 239.1.2.3:7020 (twice), 239.9.9.9:7020, 10.0.2.15:7020 and [ff05::4242]:7020 bound with SO_REUSEADDR; joined 239.1.2.3 and ff05::4242 (again -> EADDRINUSE)| -> 239.1.2.3:7021 and [ff05::4242]:7020 -> [ff05::4242]:7021 sent|lxipc: udpmc: 239.1.2.3 copied to both 239.1.2.3:7020 sockets, ff05::4242 to [ff05::4242]:7020, nothing for 239.9.9.9 (not joined), the unicast to 10.0.2.15:7020 only|lxipc: udpmc: after IP_DROP_MEMBERSHIP and IPV6_DROP_MEMBERSHIP (again -> EADDRNOTAVAIL) the groups' datagrams are not delivered|lxipc: udpmc: connected to 239.1.2.3:7021, 10 bytes written|lxipc: udpmc PASS (|udp: 0 datagrams sent, 2 received, 0 for no socket, 0 unresolved, 0 dropped|udp: multicast: 4 sent, 2 received (3 copies queued, 0 dropped), 1 for no socket|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_LXUDPMC=1 $B lxtcpmc-$_nm $L/lxtcpmc-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  echo "$_out" >$L/lxtcpmc-$_nm-boot.out
  cp $T/logmc-$_nm $L/lxtcpmc-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpmc-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpmc-$_nm.log /workspace/forge-logs/lxtcpmc-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpmc-$_nm-boot.out /workspace/forge-logs/lxtcpmc-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logmc-$_nm /workspace/forge-logs/lxtcpmc-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm multicast boot [$_out] peer [$(tail -n 1 $T/logmc-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logmc-$_nm 2>/dev/null)" != "mcastpeer: done ok" ]; then
    echo "$_nm: multicast host peer did not finish clean ($(tail -n 1 $T/logmc-$_nm 2>/dev/null))"
  fi
}
onef() {
  # onef() DEVICE NAME: the IP fragment boot on a stream netdev to fragpeer (the guest's whole network:
  # no hand-made fragment crosses slirp); prints nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/portfr-$_nm
  : > $T/logfr-$_nm
  $PF $T/portfr-$_nm $T/logfr-$_nm > $L/lxtcpfr-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/portfr-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/portfr-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: fragment host peer did not start ($(cat $L/lxtcpfr-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|lxipc: udpfr: 10.0.2.15:7030 -> 10.0.2.98:7031 and [fec0::15]:7030 -> [fec0::98]:7031 sent (SO_REUSEADDR)|lxipc: udpfr: reserve: nine 300-byte datagrams in order (.97, reclaim by .55, .97 kept, .52, .53, .97 by the reserve, .62, .63, .64); no stray datagram|lxipc: udpfr: timeout: a fragment 35 s after its first completed no datagram (expired)|lxipc: udpfr: IPv4: 400 bytes in 3 fragments (in order, reversed), two interleaved 300-byte datagrams, 300 bytes each from .98 and .97 under the per-source limit; no stray datagram|lxipc: udpfr: IPv6: 400 bytes in 3 fragments (in order, reversed), two interleaved 300-byte datagrams, 300 bytes each from .98 and .97 under the per-source limit; no stray datagram|lxipc: udpfr: FRAG got4 and FRAG done sent|lxipc: udpfr PASS (|udp: 6 datagrams sent, 24 received, 0 for no socket, 0 unresolved, 0 dropped|udp: fragments: 71 received, 21 datagrams reassembled, 2 too big, 3 overlapping, 0 table full, 3 incomplete, 4 source limit, 1 evicted, 1 reserve|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_LXUDPFR=1 $B lxtcpfr-$_nm $L/lxtcpfr-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  if echo "$_out" | grep -q "HANG: killed after"; then
    _out="$_out $(peer_retry lxtcpfr $_nm FORGE_BOOT_LXUDPFR $PF "$_dev" "$@")"
  fi
  echo "$_out" >$L/lxtcpfr-$_nm-boot.out
  cp $T/logfr-$_nm $L/lxtcpfr-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpfr-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpfr-$_nm.log /workspace/forge-logs/lxtcpfr-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpfr-$_nm-boot.out /workspace/forge-logs/lxtcpfr-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logfr-$_nm /workspace/forge-logs/lxtcpfr-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm fragment boot [$_out] peer [$(tail -n 1 $T/logfr-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logfr-$_nm 2>/dev/null)" != "fragpeer: done ok" ]; then
    echo "$_nm: fragment host peer did not finish clean ($(tail -n 1 $T/logfr-$_nm 2>/dev/null))"
  fi
}
onei() {
  # onei() DEVICE NAME: the ICMP error boot on a stream netdev to icmppeer (the guest's whole network:
  # no hand-made ICMP error crosses slirp); prints nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/porticmp-$_nm
  : > $T/logicmp-$_nm
  $PIC $T/porticmp-$_nm $T/logicmp-$_nm > $L/lxtcpic-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/porticmp-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/porticmp-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: ICMP host peer did not start ($(cat $L/lxtcpic-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|lxipc: udpicmp: IPv4 UDP: net, host unreachable and time exceeded keep no error; frag needed -> POLLERR, read EMSGSIZE once; prohibited -> SO_ERROR EHOSTUNREACH once; unconnected ignores|lxipc: udpicmp: IPv6 UDP: net, host unreachable and time exceeded keep no error; packet too big -> POLLERR, read EMSGSIZE once; prohibited -> SO_ERROR EACCES once; unconnected ignores|lxipc: udpicmp: IPv4 TCP connect: net unreachable ENETUNREACH, host unreachable and time exceeded EHOSTUNREACH, frag needed and wrong sequence ignored, port unreachable ECONNREFUSED|lxipc: udpicmp: IPv6 TCP connect: no route ENETUNREACH, address unreachable and hop limit exceeded EHOSTUNREACH, too big and wrong sequence ignored, port unreachable ECONNREFUSED|lxipc: udpicmp: ICMP done sent|lxipc: udpicmp PASS (| connect failed: ENETUNREACH (ICMP net unreachable)| connect failed: EHOSTUNREACH (ICMP host unreachable)| connect failed: EHOSTUNREACH (ICMP time exceeded)| connect failed: ECONNREFUSED (ICMP port unreachable)|udp: 15 datagrams sent, 14 received, 0 for no socket, 0 unresolved, 0 dropped|udp: ICMP errors (not port unreachable): 4 kept for a connected socket, 6 soft (ignored), 4 hard for an unconnected socket (ignored), 0 for no socket|tcp: ICMP errors: 8 failed a connect (SYN_SENT), 2 fragmentation needed (ignored), 2 wrong sequence number (ignored), 0 for no connection in SYN_SENT (ignored)|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_LXICMP=1 $B lxtcpic-$_nm $L/lxtcpic-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  if echo "$_out" | grep -q "HANG: killed after"; then
    _out="$_out $(peer_retry lxtcpic $_nm FORGE_BOOT_LXICMP $PIC "$_dev" "$@")"
  fi
  echo "$_out" >$L/lxtcpic-$_nm-boot.out
  cp $T/logicmp-$_nm $L/lxtcpic-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpic-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpic-$_nm.log /workspace/forge-logs/lxtcpic-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpic-$_nm-boot.out /workspace/forge-logs/lxtcpic-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logicmp-$_nm /workspace/forge-logs/lxtcpic-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm ICMP boot [$_out] peer [$(tail -n 1 $T/logicmp-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logicmp-$_nm 2>/dev/null)" != "icmppeer: done ok" ]; then
    echo "$_nm: ICMP host peer did not finish clean ($(tail -n 1 $T/logicmp-$_nm 2>/dev/null))"
  fi
}
oneu() {
  # onei() DEVICE NAME: the ICMP port-unreachable-we-send boot on a stream netdev to unreachpeer (the guest's whole network:
  # no hand-made ICMP from the guest crosses slirp); prints nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/portur-$_nm
  : > $T/logur-$_nm
  $PUR $T/portur-$_nm $T/logur-$_nm > $L/lxtcpur-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/portur-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/portur-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: unreach host peer did not start ($(cat $L/lxtcpur-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|lxipc: udpur: 10.0.2.15:7070 -> 10.0.2.98:7072 and [fec0::15]:7080 -> [fec0::98]:7082 sent|lxipc: udpur: bound sockets got UR have4 and UR have6; closed ports 7071 and 7081 got nothing (the kernel sent ICMP port unreachable)|lxipc: udpur: UR done sent|lxipc: udpur PASS (|udp: ICMP error rate limit self-test OK: per-destination burst 6|udp: ICMP error bad-source self-test OK: IPv4 0/8, 127/8, 224/4, 240/4 and the directed broadcast, IPv6 ::, ::1 and ff00::/8, a multicast or broadcast source MAC|udp: ICMP error quote self-test OK: IPv4 IHL 5, 6 and 15 quote 28, 32 and 68 bytes (IHL x 4 + 8)|udp: 3 datagrams sent, 2 received, 35 for no socket, 0 unresolved, 0 dropped|udp: 20 port unreachable sent, 4 rate-limited, 11 bad source|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_LXICMPOUT=1 $B lxtcpur-$_nm $L/lxtcpur-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  echo "$_out" >$L/lxtcpur-$_nm-boot.out
  cp $T/logur-$_nm $L/lxtcpur-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpur-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpur-$_nm.log /workspace/forge-logs/lxtcpur-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpur-$_nm-boot.out /workspace/forge-logs/lxtcpur-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logur-$_nm /workspace/forge-logs/lxtcpur-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm unreach boot [$_out] peer [$(tail -n 1 $T/logur-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logur-$_nm 2>/dev/null)" != "unreachpeer: done ok" ]; then
    echo "$_nm: unreach host peer did not finish clean ($(tail -n 1 $T/logur-$_nm 2>/dev/null))"
  fi
}
onea() {
  # onea() DEVICE NAME: the close-during-EINPROGRESS boot on a stream netdev to abandonpeer (the guest's whole
  # network: the peer sees every guest frame, the abandon RST included); prints nothing on success, the failure text otherwise
  _dev=$1; _nm=$2; shift 2
  rm -f $T/portab-$_nm
  : > $T/logab-$_nm
  $PAB $T/portab-$_nm $T/logab-$_nm > $L/lxtcpab-$_nm-peer.out 2>&1 &
  _pp=$!
  for _i in $(seq 1 50); do [ -s $T/portab-$_nm ] && break; sleep 0.1; done
  _sp=$(cat $T/portab-$_nm 2>/dev/null)
  if [ -z "$_sp" ]; then
    kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
    echo "$_nm: abandon host peer did not start ($(cat $L/lxtcpab-$_nm-peer.out))"
    return
  fi
  _mark="$_nm: |tcp: abandon RST self-test OK: |tcp: stale-segment self-test OK: |tcp: ARP-to-SYN self-test OK: |tcp: TIME_WAIT slot index self-test OK: |udp: fragment table self-test OK: |udp: fragment reserve self-test OK: |tcp: SYN-RCVD reap self-test OK: |linux: Linux ABI personality ready (90 syscalls)|sh: run lxipc: 2 grants from its manifest|lxipc: AF_INET6 SOCK_STREAM: ::1 -> ECONNREFUSED, no /net grant -> EACCES, no neighbor advertisement -> EHOSTUNREACH|lxipc: PASS (|lxipc: reuse a: holding 10.0.2.15:7301 and [fec0::15]:7302 with SO_REUSEADDR set|lxipc: reuse a PASS (|lxipc: reuse b PASS (|lxipc: tcpab: nonblocking connect 10.0.2.98:7090 EINPROGRESS, SYN seen, closed during EINPROGRESS|lxipc: tcpab6: nonblocking connect [fec0::98]:7090 EINPROGRESS, SYN seen, closed during EINPROGRESS|lxipc: tcpab: AB done sent|lxipc: tcpab PASS (|tcp: close during a connect: 2 abandon RSTs queued, 2 sent by the worker, 0 dropped (queue full)|shell session: frames leaked 0, heap leaked 0|KERNEL OK|kexec handoff OK|debug-exit "
  _out=$(FORGE_BOOT_LXAB=1 $B lxtcpab-$_nm $L/lxtcpab-$_nm.log 360 "$_mark" "$FB" -- "$@" \
    -netdev "stream,id=tn,server=off,addr.type=inet,addr.host=127.0.0.1,addr.port=$_sp" -device $_dev,netdev=tn \
    -boot d -cdrom $ISO 2>&1) || true
  # the peer exits on its own after its last step; give it a moment, then stop it
  for _i in $(seq 1 50); do kill -0 $_pp 2>/dev/null || break; sleep 0.1; done
  kill $_pp 2>/dev/null; wait $_pp 2>/dev/null
  echo "$_out" >$L/lxtcpab-$_nm-boot.out
  cp $T/logab-$_nm $L/lxtcpab-$_nm-peer.log 2>/dev/null || true
  if ! echo "$_out" | grep -q "^PASS os/lxtcpab-$_nm "; then
    _ts=$(date '+%Y%m%d-%H%M%S')
    cp -a $L/lxtcpab-$_nm.log /workspace/forge-logs/lxtcpab-$_nm-$_ts.fail.log 2>/dev/null || true
    cp -a $L/lxtcpab-$_nm-boot.out /workspace/forge-logs/lxtcpab-$_nm-$_ts.fail-boot.out 2>/dev/null || true
    cp -a $T/logab-$_nm /workspace/forge-logs/lxtcpab-$_nm-$_ts.fail-peer.log 2>/dev/null || true
    echo "$_nm abandon boot [$_out] peer [$(tail -n 1 $T/logab-$_nm 2>/dev/null)]"
    return
  fi
  if [ "$(tail -n 1 $T/logab-$_nm 2>/dev/null)" != "abandonpeer: done ok" ]; then
    echo "$_nm: abandon host peer did not finish clean ($(tail -n 1 $T/logab-$_nm 2>/dev/null))"
  fi
}
r1=$(one virtio-net-pci,disable-modern=on virtio-net "$@")
r2=$(one e1000 e1000 "$@")
r3=$(one6 virtio-net-pci,disable-modern=on virtio-net "$@")
r4=$(one6 e1000 e1000 "$@")
r5=$(oneb virtio-net-pci,disable-modern=on virtio-net "$@")
r6=$(oneb e1000 e1000 "$@")
r7=$(onem virtio-net-pci,disable-modern=on virtio-net "$@")
r8=$(onem e1000 e1000 "$@")
r9=$(onef virtio-net-pci,disable-modern=on virtio-net "$@")
r10=$(onef e1000 e1000 "$@")
r11=$(onei virtio-net-pci,disable-modern=on virtio-net "$@")
r12=$(onei e1000 e1000 "$@")
r13=$(oneu virtio-net-pci,disable-modern=on virtio-net "$@")
r14=$(oneu e1000 e1000 "$@")
r15=$(onea virtio-net-pci,disable-modern=on virtio-net "$@")
r16=$(onea e1000 e1000 "$@")
if [ -n "$r1$r2$r3$r4$r5$r6$r7$r8$r9$r10$r11$r12$r13$r14$r15$r16" ]; then
  _r="$r1"
  for _x in "$r2" "$r3" "$r4" "$r5" "$r6" "$r7" "$r8" "$r9" "$r10" "$r11" "$r12" "$r13" "$r14" "$r15" "$r16"; do [ -n "$_x" ] && _r="$_r${_r:+; }$_x"; done
  echo "FAIL os/lxtcp ($_r)"
  exit 0
fi
echo "PASS os/lxtcp (virtio-net and e1000: the IPv4 and IPv6 host peers each received the 12030 bytes the guest sent, in order; TIME_WAIT (3 s here) held the local port of a connection we closed first, IPv4 and IPv6; two sandboxes connected to the same IPv4 peer at once with distinct local ports; inbound: a host peer connected in to 10.0.2.15:7001 and got its 12000 bytes back, no listener and a full backlog refused with RST; inbound IPv6: a stream-netdev peer at fec0::98 connected in to [fec0::15]:7001 and got its 12000 bytes back, no listener and a full backlog refused with RST; a SYN flood from it (SYNs never ACKed) held 2 handshakes on one listener, the 3rd and one to a second listener were refused (SYN-RCVD caps 2 per listener, 2 in total) while another sandbox's connect still succeeded, and nothing reached an accept queue; and its second address fec0::97 sent 500 bytes of UDP to [fec0::15]:7001 and got them back; UDP: the IPv4 and IPv6 UDP host peers each echoed and kept the 12030 bytes the guest sent, 500 bytes came in through a hostfwd and back, 52 datagrams each way; ICMP port unreachable from a closed host port gave a connected socket ECONNREFUSED (POLLERR; read, write, SO_ERROR once each), IPv4 and IPv6, and left an unconnected socket without an error; SO_REUSEADDR shared NIC UDP ports, IPv4 and IPv6, with delivery to the socket connected to the sender, else the newest unconnected one, never one connected elsewhere; IPv4 broadcast: without SO_BROADCAST EACCES, with it a limited broadcast reached the host peer through slirp (no reply, not in the 60 / 52), and on a stream netdev to a raw-Ethernet peer a directed 10.0.2.255 broadcast went out in an ff:ff:ff:ff:ff:ff frame while 10.0.2.255 and 255.255.255.255 broadcasts came in, copied to every socket bound to that address and port and to no other; multicast on a stream netdev: IP_ADD_MEMBERSHIP / IPV6_ADD_MEMBERSHIP errnos as Linux, datagrams to 239.1.2.3 and ff05::4242 went out in group-MAC frames with TTL / hop limit 1, came in copied to every socket bound to the joined group and port (none for a group not joined), and stopped after the drops; no IGMP or MLD in this slice; IP fragments on a stream netdev: fragmented IPv4 and IPv6 UDP to 10.0.2.15 and fec0::15 was reassembled in order, reversed and interleaved, and a too-big, an overlapping and an incomplete datagram were dropped, not delivered; ICMP errors on a stream netdev: an ICMP or ICMPv6 net unreachable, host unreachable and time exceeded kept no error on a connected UDP socket (soft), fragmentation needed / packet too big gave EMSGSIZE once (POLLERR, read) and administratively prohibited EHOSTUNREACH / EACCES once (SO_ERROR), an unconnected socket ignored both, and a TCP connect in SYN_SENT failed with ENETUNREACH, EHOSTUNREACH (host unreachable, time exceeded) or ECONNREFUSED (port unreachable), while fragmentation needed and a quoted wrong sequence number were ignored; ICMP port unreachable we send on a stream netdev: a unicast IPv4 or IPv6 UDP datagram to a closed port was answered with ICMP type 3 code 3 or ICMPv6 type 1 code 4 quoting it, a burst of 8 datagrams to a closed port from a new source was answered 6 times, no more until the timeout (1000 ms IPv4, 100 ms IPv6), then once (the per-destination limit, burst 6; the host-wide limit and the table are checked by the boot self-test), 11 datagrams to a closed port from bad sources (IPv4 0.0.0.0, 127.0.0.1, 224.0.0.1, 240.0.0.1, 255.255.255.255, 10.0.2.255, IPv6 ::, ::1, ff02::1, and a broadcast or multicast source MAC) were answered with no ICMP error while a unicast one right after still was, and a datagram to a bound port was delivered and produced no ICMP; close during EINPROGRESS on a stream netdev: after the peer saw the guest's SYN, the guest closed the connecting socket and the peer saw the abandon RST|ACK at ISN + 1 on the wire before the guest's 'closed', IPv4 and IPv6, virtio-net and e1000)"
exit 0
