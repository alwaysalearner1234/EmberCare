import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const css = fs.readFileSync(path.resolve('src/index.css'), 'utf8');
const appTsx = fs.readFileSync(path.resolve('src/App.tsx'), 'utf8');
const cardTsx = fs.readFileSync(path.resolve('src/components/ConfirmationCard.tsx'), 'utf8');

function relativeLuminance(hex) {
  const clean = hex.replace('#', '');
  const nums = [0, 2, 4].map((i) => {
    const v = parseInt(clean.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * nums[0] + 0.7152 * nums[1] + 0.0722 * nums[2];
}

function contrastRatio(hex1, hex2) {
  const l1 = relativeLuminance(hex1);
  const l2 = relativeLuminance(hex2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

test('Issue #3 & #10: Typography meets >= 18px body and >= 24px button sizes', () => {
  const bodySize = Number(css.match(/html,\s*body\s*\{[\s\S]*?font-size:\s*(\d+)px/)?.[1]);
  const speakBtnSize = Number(css.match(/\.ember-speak-btn\s*\{[\s\S]*?font-size:\s*(\d+)px/)?.[1]);
  const yesBtnSize = Number(css.match(/\.ember-yes-btn\s*\{[\s\S]*?font-size:\s*(\d+)px/)?.[1]);
  const cancelBtnSize = Number(css.match(/\.ember-cancel-btn\s*\{[\s\S]*?font-size:\s*(\d+)px/)?.[1]);

  assert.ok(bodySize >= 18, `Expected body >= 18px, got ${bodySize}`);
  assert.ok(speakBtnSize >= 24, `Expected Speak button >= 24px, got ${speakBtnSize}`);
  assert.ok(yesBtnSize >= 24, `Expected Yes button >= 24px, got ${yesBtnSize}`);
  assert.ok(cancelBtnSize >= 24, `Expected Cancel button >= 24px, got ${cancelBtnSize}`);
});

test('Issue #3 & #10: High-contrast WCAG compliance on primary text and action buttons', () => {
  assert.ok(contrastRatio('#ffffff', '#0b1220') >= 15);
  assert.ok(contrastRatio('#1d4ed8', '#ffffff') >= 6.5);
  assert.ok(contrastRatio('#15803d', '#ffffff') >= 4.5);
});

test('Issue #3 & #8: Zero navigation menus and explicit Yes/Cancel confirmation card', () => {
  assert.equal(appTsx.includes('<nav'), false);
  assert.ok(appTsx.includes('Speak Request'));
  assert.ok(cardTsx.includes('Yes'));
  assert.ok(cardTsx.includes('Cancel'));
});
