# Imagscii

[![webapp](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/webapp.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/webapp.yml)
[![api-client](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/api-client.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/api-client.yml)

Imagscii turns an uploaded image, or a frame from your webcam, into an ASCII-art JPEG. The web app sends the image to the API client. The API client calls the public [Imagscii](https://github.com/ScriptLineStudios/Imagscii) service and returns the JPEG. The web app also stores the original upload in MongoDB.

## Team

- [Sai Shettar](https://github.com/saishettar)
- [Sienna](https://github.com/SiennaSSM)
- [Marco](https://github.com/MarcoHGulino)
- [Elton](https://github.com/elbow74)

## Container images

- Web app: [saishettar/imagscii-webapp](https://hub.docker.com/r/saishettar/imagscii-webapp)
- API client: [saishettar/imagscii-api-client](https://hub.docker.com/r/saishettar/imagscii-api-client)

## Deployed services

The web app is [https://imagscii-webapp-production.up.railway.app](https://imagscii-webapp-production.up.railway.app).

The API client health check is [https://imagscii-api-client-production.up.railway.app/health](https://imagscii-api-client-production.up.railway.app/health).

## Run locally

Use Python 3.12. The two custom subsystems are `api-client` and `webapp`. MongoDB is the database. No starter data has to be imported: the `images` collection and GridFS files are created on the first upload.

### API client

From the repository root:

```bash
cd api-client
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PORT=5001 python app.py
```

On Windows PowerShell:

```powershell
cd api-client
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PORT = "5001"
python app.py
```

The API client listens on port 5001. It does not read a `.env` file. These variables are optional:

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `5001` | Port the API client listens on |
| `IMAGSCII_BASE_URL` | `https://imagscii.com` | Imagscii service the API client calls |

Check it with [http://localhost:5001/health](http://localhost:5001/health). The response is `{"service":"api-client","status":"ok"}`.

### Web app

In a second terminal, from the repository root:

```bash
cd webapp
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, use `py -3.12` and `.\.venv\Scripts\Activate.ps1`, then `Copy-Item .env.example .env`.

Edit `webapp/.env` so it contains:

```bash
API_CLIENT_URL=http://localhost:5001
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=ASCII_app
PORT=5000
```

`webapp/.env.example` currently spells the Atlas scheme `mongodb+svr`. The working Atlas scheme is `mongodb+srv`. For MongoDB Atlas, set `MONGO_URI` to the connection string from Atlas, including the username and password, and set `MONGO_DB_NAME` to the database name. For MongoDB running on your own machine, the values above are enough. Start that database before the web app if you want uploads saved.

Then start the web app:

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000). On macOS, port 5000 is often taken by AirPlay. Set `PORT=5002` in `webapp/.env` and open [http://localhost:5002](http://localhost:5002).

The web app reads `webapp/.env` on startup. These are its variables:

| Variable | Default | Purpose |
|---|---|---|
| `API_CLIENT_URL` | `http://localhost:5001` | API client the web app calls |
| `MONGO_URI` | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGO_DB_NAME` | `ASCII_app` | Database name |
| `PORT` | `5000` | Port the web app listens on |

Both processes must be running to convert an image. If MongoDB is down, conversion still returns the JPEG and the upload is not saved.

### Tests

With each virtual environment activated:

```bash
cd webapp
python -m pytest
```

```bash
cd api-client
python -m pytest --cov=app --cov=imagscii_client --cov-report=term-missing --cov-fail-under=80
```

Both suites fail if coverage is under 80 percent.

### Docker

Start the API client:

```bash
docker run --rm -p 5001:5001 -e PORT=5001 saishettar/imagscii-api-client:latest
```

Start the web app. `host.docker.internal` lets the container reach the API client on your machine. On Linux, add `--add-host=host.docker.internal:host-gateway`.

```bash
docker run --rm -p 5000:5000 \
  -e PORT=5000 \
  -e API_CLIENT_URL=http://host.docker.internal:5001 \
  -e MONGO_URI=mongodb://host.docker.internal:27017 \
  -e MONGO_DB_NAME=ASCII_app \
  saishettar/imagscii-webapp:latest
```

Open [http://localhost:5000](http://localhost:5000).