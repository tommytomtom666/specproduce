# Interface between SpecProduce and the app for production planning and the shop floor terminal

Version 1, draft. The existing Django app was not available when this was designed, so field names and responsibilities are proposals.
The full list of fields is in `openapi.yaml` (`GET /api/v1/openapi.yaml`).

## Who is responsible for what

| Data | Owner | The other app |
|---|---|---|
| Design, version, drawings, laser files, bill of materials | SpecProduce | reads |
| Order, work steps, planned workstation, standard time | SpecProduce, frozen on release | reads |
| Good and scrap quantities, status of each step | SpecProduce | reports |
| People, login, shifts, sequence at the terminal | existing app | keeps its own |

## Workflow

1. A version is released in SpecProduce. This creates order `FA-YYYY-NNNN` with work steps numbered in tens.
2. The terminal polls `GET /steps?workstation=LASER-1&status=pending,running,interrupted`. `ready` is true once all preceding steps are finished.
3. `GET /steps/{id}` returns dimensions, article number, assembly notes and the documents with address and SHA-256 checksum.
4. The operator reports `started`, `partial_qty`, `interrupted` or `done` to `POST /steps/{id}/feedback`.

```
pending ──started──▶ running ──done──▶ done
                      │  ▲
          interrupted▼  │started
                   interrupted
```

`partial_qty` only changes the quantities. Finished steps accept no further reports.

## Rules

- **Login:** `Authorization: Bearer <Token>`. The token belongs on the other app's server, never in the browser at the terminal.
- **Quantities** are increments since the last report.
- **Retry after a network error:** send the same `key` (UUID) again, it is only booked once.
- **Immutable:** Released steps and documents never change. A design change creates a new version and a new order.
- **Polling instead of notifications:** The terminal asks every few seconds. SpecProduce does not need to know the other app.
- **Errors:** `{"error": "Text"}` with status 400 (invalid data), 401 (token), 404 (unknown), 409 (already finished or cancelled).
- **Changes to the interface:** New fields are added without notice, please ignore unknown fields. Breaking changes get `/api/v2/`.

## Connecting

- Copy `specproduce_client.py` into the existing app, it needs no further packages.
- `example_terminal.py` is a working terminal in a single file and shows every call.
- Two options: show the data directly as in the example, or import orders regularly into your own tables. The keys for that are `number` on the order and `id` on the step.
- Terminal on another machine: start SpecProduce with `--terminal <address>:8001`. Then only `/api/v1/` is reachable on the company network, unencrypted.

## To be checked against the existing app

1. Do the workstations there have the same names as in the machine park (`LASER-1`, `BEND-1`)? Otherwise a mapping is needed.
2. Does it assign its own order numbers that SpecProduce should carry along?
3. Should people be sent along, and in what form (name or staff number)?
4. Should production planning be allowed to reschedule steps there? In version 1 this is only possible before release in SpecProduce.
