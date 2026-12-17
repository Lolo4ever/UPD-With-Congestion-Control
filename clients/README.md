# Clients

Test clients used to exercise the servers:

    ./clientX <server-ip> <server-port> <file-name>

| Client | Network characteristics | Matching server |
|---|---|---|
| `client1` | High delay, large receive window | `fixed_window_server`, `multi_client_server` |
| `client2` | Receive window of 30 packets; drops anything beyond that | `adaptive_window_server` |