# Architecture

SpecProduce is one application made of modules with a fixed order. There are no microservices, but every module can be exchanged without touching the ones below it.

## Modules

Every folder in `studio/` is a module. **A module may only use the ones below it in this table.** `studio/tests_modules.py` checks that on every test run.

| Module | What it does |
|---|---|
| `web` | Pages and the JSON interface for the shop floor. Nothing else may use it |
| `samples` | The bundled sample projects, loaded one by one when somebody wants them. Can be taken out |
| `combining` | Joins projects at their connections, with pages, tables and translations of its own. Outside of it only the configurator page (`web/project_views.py`) uses it, through `combining/attached.py` |
| `orders` | Published configurators and customer orders |
| `pipeline` | Runs: analysis, code, model, and building blocks written by AI |
| `ai` | Language models, agents, their tools and prompts, costs |
| `design` | Versions, specifications in force, changes, building blocks, rebuild from STEP, knowledge base |
| `production` | Machine park, process plan, production orders |
| `models.py` | Database tables |
| `electronics` | Circuit and software of a product. Adds its checks to every measurement |
| `engine` | Starts the locked CAD process, previews, parts library, tools, manual changes |
| `spec` | What a specification, a rulebook and a configurator are. No database, no files of other modules |
| `cad` | Geometry, drawings, FEM, motion. Runs in a process of its own without Django |
| `storage` | Large files |
| `jobs` | Long work |
| `wording.py` | Translation of stored texts |

A new module gets its place in `ORDER` in `studio/tests_modules.py`. If a lower module needs something from a higher one, it offers a list or a parameter and the
higher one enters itself, as `electronics` does in `studio/apps.py` with `execution.EXTENSIONS`.

## What can be exchanged

| Interface | Implementations | Chosen by |
|---|---|---|
| Long work, `studio/jobs/` | `Threads` in the web server, `Broker` with Celery workers, `Inline` for tests | `SPECPRODUCE_BROKER` |
| Large files, `studio/storage/` | `Disk` leaves them in the project folder, `Bucket` uses any S3 compatible store, `Folder` | `SPECPRODUCE_S3_URL` |
| Checks on a measurement | `electronics/controls.py` | `execution.EXTENSIONS` |
| Language model per task | OpenRouter, Anthropic | Admin, *AI models* |
| Two projects in a combination | Every design with the matching side of a connection type, `combining/types/` and your own in the data folder | *Combinations*, *Swap* |
| CAD process | `cad/worker.py`, talks through files: `spec.json` and `model.py` in, `measurement.json`, `scene.json` and exports out | `execution.WORKER` |

## Long work

```mermaid
flowchart LR
  W[Web page] -- "jobs.submit" --> DB[(Jobs in the database)]
  W -- number of the job --> B[[Message broker]]
  B -- ai --> A[worker-ai: runs with a language model]
  B -- build --> C[worker-build: complete CAD builds]
  B -- quick --> Q[worker-quick: previews]
  A & C & Q -- large results --> S[(Bucket)]
  W -- reads --> S
```

Three queues, so that a preview never waits behind a run that takes hours. The broker only carries the number of a job. State, error and sign of life are in the
database (Admin, *Background jobs*), so a job that is delivered twice runs once, and a run whose worker has died shows as an error and can be restarted. Runs with a language model
are never repeated by themselves, because they cost money.

Started with `start.sh` there is no broker, the web server does the work in threads.

## Files

While a version is being worked on, everything lies in its folder, because the locked CAD process sees nothing else. When it is finished, results from 100 kB on (STEP, STL, mesh, drawings,
pictures) move to the bucket, under the same path as in the folder. Specification, code and measurements stay in the folder. If the bucket cannot be reached, the files simply stay
where they are. Uploaded parts and originals also stay in the project folder.

## Limits

Web page and workers share the data folder and the SQLite database in it, so they have to run on the same machine. For several machines the database would have to become PostgreSQL and
the working folders a shared drive. Short questions to a language model, such as filling in a form, and reading an uploaded STEP file still run inside the request.
