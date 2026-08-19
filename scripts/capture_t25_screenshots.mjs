import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ARTIFACT_DIR = path.resolve('C:/Users/kusha/.gemini/antigravity-ide/brain/160f92ce-9a97-4a1b-beec-e14974bd5221');

async function captureScreenshots() {
  console.log('Launching browser for T25 screenshot capture...');
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  console.log('Navigating to http://localhost:5173/ ...');
  await page.goto('http://localhost:5173/');
  await page.waitForTimeout(1000);

  // 1. Navigate to 06 Experiment Mode
  console.log('Clicking on 06 Experiment Mode in sidebar...');
  await page.click('text=06 Experiment Mode');
  await page.waitForTimeout(1000);

  // Screenshot 1: Experiment Mode menu entry & configuration surface with NOT THE JUDGED WALKTHROUGH label
  const shot1 = path.join(ARTIFACT_DIR, 't25_experiment_menu_and_config.png');
  await page.screenshot({ path: shot1, fullPage: false });
  console.log(`Saved Screenshot 1: ${shot1}`);

  // 2. Configure 10 rounds and launch simulation
  console.log('Selecting 10 rounds and launching experiment...');
  await page.click('button:has-text("10R")');
  await page.waitForTimeout(300);
  await page.click('button:has-text("LAUNCH EXPERIMENT SIMULATION")');

  // Wait for events to populate
  console.log('Waiting for experiment events to stream in...');
  await page.waitForTimeout(4000);

  // Screenshot 2: Active experiment simulation with live events table and persistent disclaimer
  const shot2 = path.join(ARTIFACT_DIR, 't25_experiment_simulation_active.png');
  await page.screenshot({ path: shot2, fullPage: false });
  console.log(`Saved Screenshot 2: ${shot2}`);

  // 3. Cross-screen check: Navigate to Executive Overview
  console.log('Navigating to 01 Executive Overview while experiment run is active...');
  await page.click('text=01 Executive Overview');
  await page.waitForTimeout(1000);

  // Screenshot 3: Executive Overview showing persistent NOT THE JUDGED WALKTHROUGH badge in header
  const shot3 = path.join(ARTIFACT_DIR, 't25_executive_overview_experiment_badge.png');
  await page.screenshot({ path: shot3, fullPage: false });
  console.log(`Saved Screenshot 3: ${shot3}`);

  await browser.close();
  console.log('Screenshot capture complete!');
}

captureScreenshots().catch((err) => {
  console.error('Error capturing screenshots:', err);
  process.exit(1);
});
