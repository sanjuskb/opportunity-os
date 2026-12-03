import test from 'node:test';
import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { colors, materials3D } from '@opportunity-os/design-tokens';
import { APP_CONFIG } from '@opportunity-os/shared-config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_SRC = path.resolve(__dirname, '../src');

test('Ecosystem colour mapping adheres to Concept 4 + Concept 1 directive', () => {
  assert.strictEqual(colors.ecosystem.students, '#06B6D4', 'Students must be Cyan');
  assert.strictEqual(colors.ecosystem.companies, '#3B82F6', 'Companies must be Sapphire');
  assert.strictEqual(colors.ecosystem.universities, '#10B981', 'Universities must be Emerald');
  assert.strictEqual(colors.ecosystem.opportunities, '#F59E0B', 'Opportunities must be Amber');
  assert.strictEqual(colors.ecosystem.aiCore, '#8B5CF6', 'AI Core must be Violet');
});

test('3D Architectural Maquette materials are properly defined', () => {
  assert.strictEqual(materials3D.baseplate, '#0B0F19', 'Baseplate must be dark obsidian');
  assert.strictEqual(materials3D.titanium, '#94A3B8', 'Titanium must be satin metallic');
  assert.strictEqual(materials3D.slateStructure, '#1E293B', 'Slate must be dark architectural slate');
  assert.ok(materials3D.glass.includes('rgba'), 'Glass must have transparency');
  assert.strictEqual(materials3D.emissivePath, '#38BDF8', 'Pathways must be emissive cyan');
});

test('Product brand identity matches official NexteRaS configuration', () => {
  assert.strictEqual(APP_CONFIG.APP_NAME, 'NexteRaS', 'Official product name must be NexteRaS');
  assert.strictEqual(APP_CONFIG.APP_TAGLINE, 'The Upcoming Era.', 'Official tagline must match');
});

test('Supported languages configuration supports 9 Indian regional languages', () => {
  const codes = APP_CONFIG.SUPPORTED_LANGUAGES.map((l) => l.code);
  assert.strictEqual(codes.length, 9, 'Must support exactly 9 languages');
  assert.ok(codes.includes('en'), 'Must include English');
  assert.ok(codes.includes('hi'), 'Must include Hindi');
  assert.ok(codes.includes('te'), 'Must include Telugu');
  assert.ok(codes.includes('ta'), 'Must include Tamil');
  assert.ok(codes.includes('kn'), 'Must include Kannada');
  assert.ok(codes.includes('ml'), 'Must include Malayalam');
  assert.ok(codes.includes('bn'), 'Must include Bengali');
  assert.ok(codes.includes('mr'), 'Must include Marathi');
  assert.ok(codes.includes('gu'), 'Must include Gujarati');
});

test('Landing hero HUD, RoleSwitcher, footer links, navbar, and 404 page stay consistent with 9 languages and public routes', () => {
  const hud = fs.readFileSync(path.join(WEB_SRC, 'components/landing/hero/CampusHUD.tsx'), 'utf8');
  const switcher = fs.readFileSync(path.join(WEB_SRC, 'components/landing/hero/RoleSwitcher.tsx'), 'utf8');
  const navbar = fs.readFileSync(path.join(WEB_SRC, 'components/landing/navigation/LandingNavbar.tsx'), 'utf8');
  const home = fs.readFileSync(path.join(WEB_SRC, 'app/page.tsx'), 'utf8');
  const unified = fs.readFileSync(path.join(WEB_SRC, 'components/landing/sections/UnifiedPlatformSection.tsx'), 'utf8');
  const notFoundPath = path.join(WEB_SRC, 'app/not-found.tsx');

  assert.ok(hud.includes('9 Native Languages') && !hud.includes('7 Native Languages'));
  assert.ok(switcher.includes('9 regional languages') && !switcher.includes('7 regional languages'));
  assert.ok(unified.includes('id="unified-platform"'));
  assert.ok(navbar.includes('nexteras_preferred_language') && navbar.includes('/#unified-platform'));
  for (const route of ['/about', '/features', '/how-it-works', '/ai-agents', '/sandbox/companies']) {
    assert.ok(home.includes(`href="${route}"`), `Landing footer must link to ${route}`);
  }
  assert.ok(fs.existsSync(notFoundPath), 'Custom not-found.tsx 404 page must exist');
  const notFound = fs.readFileSync(notFoundPath, 'utf8');
  assert.ok(notFound.includes('Return Home') && notFound.includes('href="/"'));
});
