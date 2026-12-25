# Mac-Specific Setup Notes

Quick reference for Mac users setting up PTaskMan.

## Python on Mac

**You already have Python 3.14.2 installed!** ✅

On Mac (with Homebrew), Python is installed as `python3`:
```bash
python3 --version  # Python 3.14.2
pip3 --version     # pip 24.x.x
```

### Option 1: Use python3 everywhere (Recommended)
Just use `python3` and `pip3` in all commands:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Option 2: Create aliases
If you prefer typing `python` instead of `python3`, add to `~/.zshrc`:
```bash
alias python=python3
alias pip=pip3
```

Then reload:
```bash
source ~/.zshrc
```

## Quick Start Checklist

- [x] Python 3.14.2 ✅
- [ ] Node.js 20+ (`node --version`)
- [ ] Docker Desktop (download from https://www.docker.com/products/docker-desktop)
- [ ] Google Cloud SDK (`brew install google-cloud-sdk`)

## Installing Missing Tools

### Docker Desktop
Download and install from: https://www.docker.com/products/docker-desktop

### Google Cloud SDK
```bash
brew install google-cloud-sdk
gcloud init
```

### Node.js (if needed)
```bash
brew install node@20
```

## Common Mac Commands

### Check what's installed
```bash
python3 --version   # Python
node --version      # Node.js
docker --version    # Docker
gcloud --version    # Google Cloud SDK
```

### Start development
```bash
# Terminal 1: PostgreSQL
docker-compose up

# Terminal 2: Backend
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload

# Terminal 3: Auth service
cd auth-service
npm install
npm run dev

# Terminal 4: Cloud Function
cd functions/fastmail_to_notion
pip install -r requirements.txt
functions-framework --target=main --debug
```

## Troubleshooting

### "command not found: python"
This is normal on Mac. Use `python3` instead.

### "command not found: docker"
Docker Desktop may not be running. Start it from Applications.

### Virtual environment issues
Always activate the venv before installing packages:
```bash
source venv/bin/activate
which python  # Should show path to venv/bin/python
```

### Port already in use
If you get "port already in use" errors:
```bash
# Find what's using the port
lsof -i :8000  # or :3001, :8080, etc.

# Kill the process
kill -9 <PID>
```

## Next Steps

Follow the main setup guide: [GETTING_STARTED.md](GETTING_STARTED.md)

Your checklist: [SETUP_TASKS.md](SETUP_TASKS.md)
