# Start LOOPIN from GitHub

You need a free GitHub account and a browser. Nothing to install.

GitHub stores code; **Codespaces** (part of GitHub) is what runs it.

1. Go to https://github.com/new. Name the repository `loopin`, choose **Private**, tick **Add a README file**, then **Create repository**.
2. On the repository page click the green **Code** button, open the **Codespaces** tab, then **Create codespace on main**. Wait for the editor to appear.
3. Drag `loopin.zip` from your computer into the file list on the left.
4. Click in the terminal at the bottom, paste this and press Enter:

   ```bash
   unzip -o loopin.zip && bash loopin/start.sh
   ```

5. Wait until it says **LOOPIN is running**. Click **Open in Browser** in the pop-up.
   (No pop-up? Open the **Ports** tab and click the globe icon next to port 8000.)
6. Click **Create an account** and start using it.

## Next time

Open your codespace from https://github.com/codespaces and run:

```bash
bash loopin/start.sh
```

Your data stays as long as the codespace exists. Deleting the codespace deletes the data.
GitHub removes codespaces that stay unused for a long time, and free use has a monthly limit.

## Save the code to your repository

Stop the app (Ctrl+C), then:

```bash
rm loopin.zip
git add loopin
git status          # no .env or .venv should be listed
git commit -m "Add LOOPIN"
git push
```

## Running on your own computer instead

With Python 3.11+ and Docker Desktop installed, run `bash start.sh` inside the `loopin` folder
(on Windows use Git Bash or WSL), or follow [docs/GUIDE.md](docs/GUIDE.md) to use your own PostgreSQL 15+.

## If something fails

Copy the last lines from the terminal and send them to me.
