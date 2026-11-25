// _auth.mjs — shared Google sign-in for the gdocs/ scripts. Reads the OAuth client and the saved sign-in from the
// folder named by $BEFORE_AFTER_GOOGLE_DIR, else "google_auth_dir" in ~/.config/before-after/config.json, else
// ~/.config/before-after itself. Nothing secret lives in the skill folder. Setup: google-docs.md.
import { google } from 'googleapis';
import fs from 'fs'; import path from 'path'; import os from 'os';

export const CONFIG_PATH = path.join(os.homedir(), '.config/before-after/config.json');
const expand = (p) => p.replace(/^~(?=$|\/)/, os.homedir());

export function config() {
  try { return JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8')); }
  catch (e) { if (e.code === 'ENOENT') return {}; throw new Error(`${CONFIG_PATH} is not valid JSON: ${e.message}`); }
}

export function authDir() {
  return expand(process.env.BEFORE_AFTER_GOOGLE_DIR || config().google_auth_dir || '~/.config/before-after');
}

export function readClient() {
  const p = path.join(authDir(), 'credentials.json');
  if (!fs.existsSync(p)) throw new Error(`No OAuth client at ${p}. See google-docs.md, step 2.`);
  const j = JSON.parse(fs.readFileSync(p, 'utf8')); const c = j.installed || j.web;
  if (!c?.client_id || !c?.client_secret) throw new Error(`${p} has no installed/web client. Download a "Desktop app" OAuth client.`);
  return c;
}

export const tokenPath = () => path.join(authDir(), 'token.json');

export function docsClient() {
  const c = readClient(); const tp = tokenPath();
  if (!fs.existsSync(tp)) throw new Error(`Not signed in to Google yet. Run: node ${path.join(path.dirname(new URL(import.meta.url).pathname), 'login.mjs')}`);
  const tok = JSON.parse(fs.readFileSync(tp, 'utf8'));
  if (!tok.refresh_token) throw new Error(`${tp} has no refresh token. Run login.mjs again.`);
  const auth = new google.auth.OAuth2(c.client_id, c.client_secret);
  auth.setCredentials({ refresh_token: tok.refresh_token });
  return google.docs({ version: 'v1', auth });
}
