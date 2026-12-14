# Final Project

An exercise to put to practice software development teamwork, subsystem communication, containers, deployment, and CI/CD pipelines. See [instructions](./instructions.md) for details.

## Running Locally

Start the API-client subsystem in one terminal:

```bash
cd api-client
pip install -r requirements.txt
PORT=5001 python app.py
```

Start the web application in a separate terminal:

```bash
cd webapp
pip install -r requirements.txt
API_CLIENT_URL=http://localhost:5001 PORT=5000 python app.py
```

Open http://localhost:5000 in your browser.

Both services must be running for image conversion to work.
The API-client communicates with the external Imagscii API.
