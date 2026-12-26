# 🛡️ Azure RBAC Insight

A local Streamlit dashboard for reviewing Azure role assignments across one or more subscriptions. It reads either live from Azure or from CSV files exported from the Azure Portal, and it only reads: it never changes anything in Azure.

![Dashboard with the sample data loaded](./docs/assets/dashboard-preview.png)

## What you get

- **Two data sources:** live fetch through the Azure SDK, or offline CSV upload.
- **Multiple subscriptions** in one view.
- **Summary numbers:** assignments, unique roles, principals and resources.
- **Charts:** top 10 roles and principal types.
- **Filters:** subscription, role and principal type.
- **Detail table:** subscription, principal, role, principal type and resource. Click a column header to sort; the table toolbar can search and download the rows as CSV.

## Requirements

| You want to | You need |
| :--- | :--- |
| Run with Python | Python 3.12 or newer, Git |
| Run with Docker | Docker with Compose v2 (`docker compose`), Git |
| Fetch live from Azure | An identity with `Reader` (or any role that includes `Microsoft.Authorization/roleAssignments/read`) **at subscription scope**, plus the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) or a service principal |
| Analyze CSV files | Nothing from Azure beyond the exported files |

Live fetch works with the public Azure cloud only.

## Quick start

```bash
git clone https://github.com/chinmaymjog/azure-rbac-insight.git
cd azure-rbac-insight
```

Then pick one of the two ways to run it. Both serve <http://localhost:8501>.

### Option A: Python

Create a virtual environment and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

For live fetch, sign in first:

```bash
az login                           # add --tenant <tenant-id> if you have several tenants
```

Start the dashboard from the repository folder:

```bash
streamlit run app.py
```

### Option B: Docker Compose

```bash
docker compose up --build
```

CSV upload works with no configuration. Live fetch needs a service principal, because the image has no Azure CLI and cannot use your `az login`. To create one with `Reader` on one subscription:

```bash
az ad sp create-for-rbac --name rbac-insight-reader --role Reader --scopes /subscriptions/<subscription-id>
```

Creating it needs permission to register applications and to assign roles. Copy the example file and fill in the values from the command output (`appId`, `password`, `tenant`):

```bash
cp .env.example .env               # .env is git-ignored; never commit it
```

```ini
AZURE_CLIENT_ID=<appId>
AZURE_CLIENT_SECRET=<password>
AZURE_TENANT_ID=<tenant>
```

Then run `docker compose up --build` again. Variables already exported in your shell take precedence over `.env`. Stop and remove the container with `docker compose down`.

## Try it with the sample data

No Azure account is needed. In the sidebar choose **CSV Upload (Offline)** and upload [`samples/sample-rbac-export.csv`](./samples/sample-rbac-export.csv). You should see 7 assignments, 4 unique roles, 7 principals and 5 resources.

## Use your own data

**Live:** choose **Azure SDK (Live)**, select subscriptions (only the first is preselected) and press **Fetch Data**. Results include assignments inherited from management groups. Principals appear as object IDs, not names. Results are cached for 10 minutes.

**CSV:** export from the Azure Portal and upload one or more files. Portal exports can include display names. See the [how-to guide](./docs/HOW_TO_GUIDE.md) for the export steps, the expected columns and a review walkthrough.

Loaded data stays on screen until you load something else or press **Clear Cache / Reset** at the bottom of the page.

## Configuration

| Setting | Default | How to change |
| :--- | :--- | :--- |
| Port (Python) | 8501 | `streamlit run app.py --server.port 8600` |
| Port (Docker) | 8501 | `RBAC_PORT=8600 docker compose up --build` |
| Listen address (Python) | `localhost` | `streamlit run app.py --server.address 0.0.0.0` |
| Upload size limit | 200 MB per file | `--server.maxUploadSize <MB>` |
| Azure credentials | your `az login` | `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID` |

Defaults for the Python run live in [`.streamlit/config.toml`](./.streamlit/config.toml).

The dashboard has **no login**. It listens on your machine only, and Docker publishes the port on `127.0.0.1` only. Anyone who can reach the port can read the loaded data and, in live mode, fetch with your credentials, so do not change this on a shared network. To use it on a remote host, tunnel the port instead: `ssh -L 8501:localhost:8501 user@host`.

## Troubleshooting

| Symptom | Cause and fix |
| :--- | :--- |
| `error: externally-managed-environment` from `pip` | Install inside a virtual environment (Option A above). On Debian and Ubuntu, first install `python3-venv`. |
| `Error fetching subscriptions: DefaultAzureCredential failed...` | Python: run `az login`. Docker: set the three `AZURE_*` variables, then `docker compose up` again. |
| `az login` done, but the wrong identity or tenant is used | Exported `AZURE_*` variables take precedence over `az login`; unset them. Or run `az login --tenant <tenant-id>`. |
| `No subscriptions found` | The identity has no role on any subscription in that tenant. A new role assignment can take a few minutes to apply. |
| `Failed to fetch for <name>: ... AuthorizationFailed` | The identity can see the subscription but cannot read role assignments at subscription scope. |
| Roles show as GUIDs | Role names could not be read, or a custom role is defined only below the subscription. |
| `This data is missing required column(s)` | The CSV lacks `RoleDefinitionName`, `ObjectType` or `ObjectId`. Export again as described in the [how-to guide](./docs/HOW_TO_GUIDE.md). |
| Names or principal types are blank or `Unknown` in a CSV | The person who exported lacked permission to read the directory (for example the Directory Readers role). |
| Docker reports `port is already allocated` | Choose another port (see Configuration). |
| The dashboard is not at port 8501 | Streamlit moves to the next free port; open the URL it prints. |
| The page does not load | Check `curl http://localhost:8501/_stcore/health` (should print `ok`), then `docker compose logs`, or the terminal running Streamlit. |

## Testing

```bash
pip install pytest
pytest tests/ -q
```

```bash
scripts/e2e.sh
```

`scripts/e2e.sh` (Linux with Docker) deploys with `docker compose`, uploads the sample CSV in a real browser, runs a live fetch through the Azure SDK against a fake network, and removes the deployment afterwards. CI runs it on every change to the app, on `main` and weekly. It does not contact Azure, so it does not prove that your Azure permissions are correct.

## Data and privacy

- Role assignment data is held in memory by the running app. The app does not write it to disk or send it to any service.
- Live fetch contacts only Microsoft's sign-in and Azure management endpoints.
- Streamlit's usage statistics are switched off.
- No credentials are stored in the repository.

## Documentation

- [How-to guide](./docs/HOW_TO_GUIDE.md): export from Azure and review access
- [Architecture notes](./docs/architecture.md): design decisions
- [Project spec](./docs/project-spec.md): goals and scope
- [Task tracker](./docs/tasks.md)
- [Contributing](./CONTRIBUTING.md) and [security policy](./SECURITY.md)

---
*Maintained by [Chinmay Jog](https://github.com/chinmaymjog) | 📖 [Read my articles on Medium](https://medium.com/@chinmaymjog)*
