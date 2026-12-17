# Protocol

All messages are UDP datagrams.

## Connection setup

    Client                         Server
      | -------- "SYN\0" ---------> |   (public port)
      | <---- "SYN-ACK<port>" ----- |   (port of the new data socket)
      | -------- "ACK\0" ---------> |
      | ---- "<file name>\0" -----> |   (data port)

## Data transfer

| Message | Format | Direction |
|---|---|---|
| Data segment | 6 ASCII digits (sequence number, starting at 1) + up to 1494 bytes | server -> client |
| Acknowledgement | `ACK` + 6-digit number (9 bytes). It is cumulative: everything up to that number was received | client -> server |
| End of transfer | `FIN` | server -> client |

The final, empty chunk of the file marks the end of the data. The server sends
`FIN` once the last data segment is acknowledged.

## Why a second port?

The public port only handles new connections. Moving each transfer to its own
port keeps the public one free, which is what lets `multi_client_server` serve
several clients at once.