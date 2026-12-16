# Imagscii

[![webapp](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/webapp.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/webapp.yml)
[![api-client](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/api-client.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/api-client.yml)
[![imagscii-server](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/imagscii-server.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-team2.5/actions/workflows/imagscii-server.yml)

Imagscii turns an uploaded image, or a frame from your webcam, into an ASCII-art JPEG. The web app sends the image to the API client. The API client sends it to the Imagscii server, which builds the JPEG. The conversion code in `imagscii-server` comes from [ScriptLineStudios/Imagscii](https://github.com/ScriptLineStudios/Imagscii) and is covered by the GPL-3.0 license in this repository. The web app stores the original upload in MongoDB. The first successful sign-in with a new username creates that account.

## Team

- [Sai Shettar](https://github.com/saishettar)
- [Sienna](https://github.com/SiennaSSM)
- [Marco](https://github.com/MarcoHGulino)
- [Elton](https://github.com/elbow74)

## Container images

- Web app: [saishettar/imagscii-webapp](https://hub.docker.com/r/saishettar/imagscii-webapp)
- API client: [saishettar/imagscii-api-client](https://hub.docker.com/r/saishettar/imagscii-api-client)
- Imagscii server: [saishettar/imagscii-server](https://hub.docker.com/r/saishettar/imagscii-server)

## Deployed services

The web app is [https://imagscii-webapp-production.up.railway.app](https://imagscii-webapp-production.up.railway.app).

The API client health check is [https://imagscii-api-client-production.up.railway.app/health](https://imagscii-api-client-production.up.railway.app/health).

The Imagscii server is [https://imagscii-server-production.up.railway.app](https://imagscii-server-production.up.railway.app). Its root URL returns Flask's 404 page. The conversion route is `POST /create/<font size>/<spacing>`.

## Run locally

Use Python 3.12. The custom subsystems are `imagscii-server`, `api-client`, and `webapp`. MongoDB is the database. No starter data has to be imported. The `users` and `images` collections and the GridFS files are created on first use. Start the three processes in this order.

### Imagscii server

From the repository root:

```bash
cd imagscii-server
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy gunicorn --bind 0.0.0.0:5002 --workers 1 --timeout 65 website:app
```

On Windows PowerShell:

```powershell
cd imagscii-server
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SDL_VIDEODRIVER = "dummy"
$env:SDL_AUDIODRIVER = "dummy"
gunicorn --bind 0.0.0.0:5002 --workers 1 --timeout 65 website:app
```

The server listens on port 5002. `python website.py` is not the local command: that starts Flask on port 5000 and does not read `PORT`.

### API client

In a second terminal, from the repository root:

```bash
cd api-client
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PORT=5001 IMAGSCII_BASE_URL=http://localhost:5002 python app.py
```

On Windows PowerShell:

```powershell
cd api-client
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PORT = "5001"
$env:IMAGSCII_BASE_URL = "http://localhost:5002"
python app.py
```

The API client listens on port 5001. It does not read a `.env` file. These variables are optional because the defaults match the local server:

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `5001` | Port the API client listens on |
| `IMAGSCII_BASE_URL` | `http://localhost:5002` | Imagscii server the API client calls |

Check it with [http://localhost:5001/health](http://localhost:5001/health). The response is `{"service":"api-client","status":"ok"}`.

### Web app

In a third terminal, from the repository root:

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
SECRET_KEY=dev-only-change-me
PORT=5000
```

`webapp/.env.example` uses the Atlas scheme `mongodb+srv`. For MongoDB Atlas, replace `MONGO_URI` with the connection string from Atlas, including the username, password, and host, and set `MONGO_DB_NAME` to the database name. For MongoDB running on your own machine, the values above are enough. Start that database before the web app if you want accounts and uploads saved.

Then start the web app:

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000). On macOS, port 5000 is often taken by AirPlay. Set `PORT=5003` in `webapp/.env` and open [http://localhost:5003](http://localhost:5003). Port 5002 belongs to the Imagscii server.

The web app reads `webapp/.env` on startup. These are its variables:

| Variable | Default | Purpose |
|---|---|---|
| `API_CLIENT_URL` | `http://localhost:5001` | API client the web app calls |
| `MONGO_URI` | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGO_DB_NAME` | `ASCII_app` | Database name |
| `SECRET_KEY` | `dev-only-change-me` | Signs the login session cookie |
| `PORT` | `5000` | Port the web app listens on |

All three processes must be running to convert an image. If MongoDB is down, conversion still returns the JPEG and the upload is not saved. To create an account, open `/login` and sign in with a new username and password.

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

```bash
cd imagscii-server
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest --cov=website --cov=ImageToAscii --cov-report=term-missing --cov-fail-under=80
```

Each suite fails if coverage is under 80 percent.

### Docker

Start the Imagscii server:

```bash
docker run --rm -p 5002:5002 -e PORT=5002 saishettar/imagscii-server:latest
```

Start the API client. `host.docker.internal` lets a container reach a service on your machine. On Linux, add `--add-host=host.docker.internal:host-gateway` to each `docker run` command below.

```bash
docker run --rm -p 5001:5001 \
  -e PORT=5001 \
  -e IMAGSCII_BASE_URL=http://host.docker.internal:5002 \
  saishettar/imagscii-api-client:latest
```

Start the web app:

```bash
docker run --rm -p 5000:5000 \
  -e PORT=5000 \
  -e API_CLIENT_URL=http://host.docker.internal:5001 \
  -e MONGO_URI=mongodb://host.docker.internal:27017 \
  -e MONGO_DB_NAME=ASCII_app \
  saishettar/imagscii-webapp:latest
```

Open [http://localhost:5000](http://localhost:5000).