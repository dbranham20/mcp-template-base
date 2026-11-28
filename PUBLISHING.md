# Publishing a server as a Railway template

Work through this in order. A server is finished when the test deploy at the end passes.

## 1. Before you build

- Read the provider's API terms: whether third-party tools are allowed, how its name may be used and whether
  its data may be passed to an AI client.
- Pick a name without the provider's trademark if the terms require it. Capitalize words and separate them
  with spaces.

## 2. Make the repo ready

- [ ] README written for the person deploying: what they need, setup steps, variables, tools, **cost**,
      **your data** (where it is stored, where it goes, how to delete it), security and troubleshooting.
- [ ] `TEMPLATE.md` filled in. Replace every capitalized placeholder. Railway rejects default text.
- [ ] Icon at `assets/icon.png`: original artwork, square PNG (512 px is enough), transparent background,
      no provider logo.
- [ ] Security review of `main`, with findings fixed.
- [ ] `main` ruleset imported: Settings -> Rules -> Rulesets -> New ruleset -> Import a ruleset, using
      `.github/ruleset-main.json`. It blocks direct pushes and requires the four CI checks.
- [ ] Commit emails, pull request text and AI session links are acceptable to publish.
- [ ] Repo made **public**. Others can't deploy from a private repo, and the icon link won't load.
- [ ] Secret scanning, push protection and CodeQL (default setup) turned on.

## 3. Create the template in Railway

Create it from scratch (workspace settings -> Templates -> New Template). Generating it from your own running
project risks copying your values into it.

| Setting | Value |
|---|---|
| Source | the repo, branch `main` |
| Volume | mount path `/data` |
| Public networking | HTTP proxy, port `8080` |
| Healthcheck path | `/health` |
| Start command | leave blank (set in `railway.json`) |

| Variable | Value | Description to enter |
|---|---|---|
| `SETUP_SECRET` | `${{secret(48, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")}}` | Generated for you. Enter it when you add or reconnect the connector in Claude. |
| `PORT` | `8080` | Port the server listens on. Leave as is. |
| `SERVICE_API_BASE` | the API's URL, if it is the same for everyone | Base URL of the API. |
| `SERVICE_API_KEY` | blank, optional | Add your key after deploying. |

`PORT` must match the HTTP proxy port. The secret's alphabet is spelled out because the server accepts only
letters, digits, `_` and `-`.

Listing:

- Overview: the contents of `TEMPLATE.md`. Write placeholders as `YOUR-DOMAIN`; text in angle brackets can be
  stripped.
- Icon: `https://raw.githubusercontent.com/OWNER/REPO/main/assets/icon.png`. Just after a push the link can
  return "not found" for a few minutes.
- Demo project: leave empty. A live project holds your own access.

## 4. Test deploy

Use the template's public page and a new project, as a stranger would.

- [ ] Deploys with nothing typed in
- [ ] `SETUP_SECRET` is 48 letters and digits
- [ ] Following only the published instructions gets you to a working server
- [ ] In a real browser, including Chrome, **Allow** on the connect page returns to Claude (the automated
      tests don't run a browser)
- [ ] A question in Claude returns real data
- [ ] The connection survives a redeploy
- [ ] Removing and re-adding the connector asks for the setup code again

## 5. After publishing

- Turn on "Wait for CI" for your own Railway service.
- Merging to `main` offers an update to everyone who deployed the template, so merge only green pull requests.
- Delete test deployments you no longer need, with their connectors.
