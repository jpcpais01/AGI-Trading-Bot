# The executor on AWS: an always-on server, set up once (about 30 minutes)

A small Linux server in AWS's Stockholm region runs the executor every 10 minutes, day and night, so your PC can be
off. It holds only the **session key** (it can place and cancel orders, never withdraw). You type your keys into it
yourself, once, over an encrypted SSH connection from your PC; Claude never sees them.

**Cost:** nothing for 6 months. AWS's Free plan gives $100 of credit and this server uses about $12 a month of it
(the t3.micro, its public IPv4 address and an 8 GB disk). The Free plan ends 6 months after you sign up: before
then we decide together whether to keep the server (about $12 a month on the Paid plan) or move the executor.

**Why Stockholm:** Polymarket must take orders from the server's country. Its restriction lists (API docs and help
centre, 2026-11-20) cover Germany, France, the UK, Italy and, in the help centre, Ireland: AWS's other EU regions.
Neither names Sweden or Portugal. A new AWS account runs in the one region AWS picks from your contact address, and
a Portuguese address gets Stockholm. The self-test asks Polymarket again from the server, and the executor places
nothing if that answer ever changes.

Have these ready (the same as for a PC, [EXECUTOR.md](EXECUTOR.md) "What you need"): your Polymarket **wallet
address**, your wallet's **owner private key**, and a **Relayer API key** with its signer address (optional).

## Part A: the AWS account (10 minutes)

1. Open [aws.amazon.com/free](https://aws.amazon.com/free) and choose **Create a free account**. Give your email and
   an account name, confirm the email, set a password.
2. When it asks for a plan, choose **Free plan**. It never charges you.
3. Give your real **Portuguese address** as the contact address: AWS picks the account's region from its country
   (Portugal: Europe (Stockholm)) and the region can't be changed later. Then the phone check, and a payment method
   only if it asks (it may hold $1 for a few days to verify you; the Free plan charges nothing).
4. Sign in to the console with your email. Turn on **MFA** when AWS offers it (an authenticator app): this account
   controls the server that holds the key.

## Part B: the server (5 minutes)

1. Check the region: if the console shows a region menu at the top right, it must say **Europe (Stockholm)**; pick
   it if not. A new account may show no menu at all: it then works in Stockholm already.
2. In the search bar type **EC2**, open it, and click **Launch instance**. Fill in only this:
   - **Name:** `poly-executor`
   - **Application and OS Images:** **Ubuntu**, then **Ubuntu Server 24.04 LTS** (marked Free tier eligible)
   - **Instance type:** **t3.micro** (Free tier eligible)
   - **Key pair:** **Create new key pair**, name `poly-executor`, type **ED25519**, format **.pem**, then
     **Create key pair**. Your browser saves `poly-executor.pem` in Downloads. It is the server's only door key:
     keep it, never put it in the repository or a chat.
   - **Network settings:** keep "Create security group", tick **Allow SSH traffic from** and pick **My IP**.
     Leave HTTP and HTTPS unticked.
   - **Configure storage:** leave the 8 GiB gp3 as it is.
3. Click **Launch instance**, then **View all instances**. When the server says **Running**, click it and copy its
   **Public IPv4 address**.

## Part C: on the server (15 minutes)

1. **Connect.** On your PC open **Command Prompt** and type, with your address in place of `<address>`:
   ```
   cd Downloads
   ssh -i poly-executor.pem ubuntu@<address>
   ```
   The first time, type `yes`. You are in when the prompt reads `ubuntu@ip-...:~$`.
2. **Install** (one paste, about 2 minutes; it touches no key). It must end with `Done:`.
   ```
   curl -fsSL https://raw.githubusercontent.com/jpcpais01/AGI-Trading-Bot/main/poly/server-setup.sh | bash
   ```
3. **Make the session key.** It asks for the wallet address, then the owner key and the Relayer key, then that
   key's signer address (Enter skips the Relayer key). Paste with Ctrl+V or a right-click. The key prompts stay
   blank while you paste: press Enter. Never paste a key at the `$` prompt.
   ```
   cd ~/AGI-Trading-Bot && .venv-poly/bin/python poly/executor.py setup
   ```
4. **Self-test.** It prints `Location: SE ... Polymarket takes orders from here`, rests one $1 bid far below a
   busy market, cancels it, and must end with **PASS**.
   ```
   .venv-poly/bin/python poly/executor.py check --order
   ```
5. **Turn it on.** It installs the schedule, runs it once to prove it, and must end with **PASS**.
   ```
   .venv-poly/bin/python poly/executor.py install
   ```
6. **Clean up your PC.** Copy any harmless word, then press **Win+V** and choose **Clear all** (Windows keeps a
   history of what you copied, owner key included), and close the page you exported the key from. Type `exit` to
   leave the server.
7. **Tell Claude** in the project chat: "self-test passed", with the wallet address and the cash the self-test
   printed (both are public). Claude then switches the council to LIVE ([MANUAL.md](MANUAL.md), "Going live").

## Afterwards

Nothing day to day. To look at it, connect as in step C1, then `cd ~/AGI-Trading-Bot` and:

| Command | What it does |
| --- | --- |
| `.venv-poly/bin/python poly/executor.py status` | the key, the schedule (next and last run), its limits, open orders, the recent log |
| `.venv-poly/bin/python poly/executor.py uninstall` | stops the schedule |
| `.venv-poly/bin/python poly/executor.py revoke` | ends the session key (asks for the owner key); Polymarket cancels its orders |
| the install line from step C2 again | updates the code, when Claude says an executor fix was merged |

Stopping the server in EC2 stops the executor; starting it again resumes the schedule by itself (the address
changes, so copy the new one). Terminate deletes the server and its key. Security patches install themselves, and the server restarts at 04:30 UTC when a
patch needs it. The session key lasts 180 days: the log and `status` warn two weeks before, and `setup` makes a new
one.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `ssh` waits, then `Connection timed out` | Your home's internet address changed. EC2, Instances, `poly-executor`, Security tab, click the security group, **Edit inbound rules**, Source **My IP**, **Save rules**. |
| `UNPROTECTED PRIVATE KEY FILE` | In Command Prompt, in Downloads: `icacls poly-executor.pem /inheritance:r /grant:r "%USERNAME%:R"`, then connect again. |
| The launch fails: the account is being verified | New AWS accounts take minutes to a few hours: try again later. |
| `Location: ... BLOCKS orders from here` | Polymarket now restricts the server's country. Tell Claude; never work around it (Polymarket's terms forbid it). |
| Anything else | Paste the output in the project chat (none of it contains a key). |

## Why this is safe

- The session key sits in `~/.poly-executor/session.key`, a file only the `ubuntu` user can read, in a folder only it
  can open; the executor refuses a key file that others can read. It can trade, never withdraw, and `revoke` ends it.
- The owner key is typed once into a hidden prompt over SSH and never written down; nothing else on the server holds
  it.
- Only your internet address can reach the server, and only with your `.pem` key.
- Every scheduled run is sandboxed by systemd: it can write only its own folder and the repository's `.git`, so it
  can't change its own code; new code arrives only when you run the install line again.
