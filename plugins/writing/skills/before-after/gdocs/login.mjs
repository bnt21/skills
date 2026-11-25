// login.mjs — one-time Google sign-in for the before/after skill. Asks only for Google Docs access, opens the
// browser for consent, and saves the sign-in to <auth dir>/token.json (owner-only permissions). Run it yourself
// in a terminal, from the skill folder: node gdocs/login.mjs
import http from 'http'; import fs from 'fs'; import { execFile } from 'child_process';
import { google } from 'googleapis';
import { authDir, readClient, tokenPath } from './_auth.mjs';

const SCOPES = ['https://www.googleapis.com/auth/documents'];
const c = readClient();
const server = http.createServer();
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const redirect = `http://127.0.0.1:${server.address().port}`;
const oauth = new google.auth.OAuth2(c.client_id, c.client_secret, redirect);
const url = oauth.generateAuthUrl({ access_type: 'offline', prompt: 'consent', scope: SCOPES });

console.log('Opening Google sign-in in the browser. If nothing opens, paste this link into a browser:\n' + url);
const opener = process.platform === 'darwin' ? 'open' : process.platform === 'win32' ? 'explorer' : 'xdg-open';
execFile(opener, [url], () => {});
const code = await new Promise((resolve, reject) => {
  server.on('request', (req, res) => {
    const u = new URL(req.url, redirect); const got = u.searchParams.get('code');
    res.end(got ? 'Signed in. You can close this tab.' : 'Sign-in did not finish. Check the terminal.');
    if (got) resolve(got); else if (u.searchParams.get('error')) reject(new Error(u.searchParams.get('error')));
  });
});
server.close();

const { tokens } = await oauth.getToken(code);
if (!tokens.refresh_token) throw new Error('Google returned no refresh token. Remove the app at myaccount.google.com/permissions and run this again.');
fs.mkdirSync(authDir(), { recursive: true, mode: 0o700 });
const tp = tokenPath();
if (fs.existsSync(tp)) fs.renameSync(tp, `${tp}.bak.${Date.now()}`);
fs.writeFileSync(tp, JSON.stringify({ refresh_token: tokens.refresh_token, scope: tokens.scope }), { mode: 0o600 });
console.log(`Saved sign-in to ${tp}`);
process.exit(0);
