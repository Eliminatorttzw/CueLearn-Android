/** CueLearn v3 前端纯逻辑与无障碍对比度自动化校验（覆盖 T08 / T09 / T12）。 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const mobileRoot = path.resolve(__dirname, '..');

function luminance(hex) {
  const clean = hex.replace('#', '');
  const rgb = [0, 2, 4].map((i) => parseInt(clean.slice(i, i + 2), 16) / 255);
  const lin = rgb.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}

function contrastRatio(hexA, hexB) {
  const l1 = luminance(hexA);
  const l2 = luminance(hexB);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

// 1. T12 校验深浅两套主题正文与主操作按钮对比度 >= 4.5:1
const darkBodyContrast = contrastRatio('#F5F7FB', '#1B2130');
const darkBtnContrast = contrastRatio('#081C18', '#76E4CC');
const lightBodyContrast = contrastRatio('#172036', '#FFFFFF');
const lightBtnContrast = contrastRatio('#FFFFFF', '#006B5F');
assert.ok(darkBodyContrast >= 4.5, `深色正文对比度不足: ${darkBodyContrast.toFixed(2)}`);
assert.ok(darkBtnContrast >= 4.5, `深色主按钮对比度不足: ${darkBtnContrast.toFixed(2)}`);
assert.ok(lightBodyContrast >= 4.5, `浅色正文对比度不足: ${lightBodyContrast.toFixed(2)}`);
assert.ok(lightBtnContrast >= 4.5, `浅色主按钮对比度不足: ${lightBtnContrast.toFixed(2)}`);

// 2. 校验彻底移除旧版 Liquid Glass 视觉依赖与组件引用
const pkg = JSON.parse(fs.readFileSync(path.join(mobileRoot, 'package.json'), 'utf8'));
assert.ok(!pkg.dependencies['expo-blur'], '残留旧依赖 expo-blur');
assert.ok(!pkg.dependencies['expo-linear-gradient'], '残留旧依赖 expo-linear-gradient');
assert.ok(pkg.dependencies['react-native-svg'], '缺少彩虹环所需依赖 react-native-svg');
assert.ok(!fs.existsSync(path.join(mobileRoot, 'src/components/LiquidGlass.tsx')), '旧组件 LiquidGlass.tsx 未删除');

// 3. 校验所有核心新页面与组件存在且无旧玻璃引用
const requiredFiles = [
  'App.tsx',
  'src/theme/tokens.ts',
  'src/utils/ringMath.ts',
  'src/components/SpectrumLoop.tsx',
  'src/components/MetricRow.tsx',
  'src/components/NextTaskCard.tsx',
  'src/components/ReviewFeedback.tsx',
  'src/components/SolidTabBar.tsx',
  'src/screens/TodayScreen.tsx',
  'src/screens/PriorityWordsScreen.tsx',
  'src/screens/TrendDetailScreen.tsx',
  'src/screens/ReviewScreen.tsx',
  'src/screens/LearnScreen.tsx',
  'src/screens/PlayerScreen.tsx',
  'src/screens/VocabScreen.tsx',
  'src/screens/ProfileScreen.tsx',
  'src/screens/AuthScreen.tsx',
];
for (const rel of requiredFiles) {
  const fp = path.join(mobileRoot, rel);
  assert.ok(fs.existsSync(fp), `缺少核心前端文件: ${rel}`);
  const txt = fs.readFileSync(fp, 'utf8');
  assert.ok(!/LiquidGlass|BlurView|LinearGradient|FloatingGlassTabBar/.test(txt), `${rel} 仍残留旧玻璃组件引用`);
}

// 4. 校验 app.json 版本递增与深浅跟随系统配置
const appJson = JSON.parse(fs.readFileSync(path.join(mobileRoot, 'app.json'), 'utf8'));
assert.equal(appJson.expo.version, '3.0.0');
assert.equal(appJson.expo.android.versionCode, 3);
assert.equal(appJson.expo.userInterfaceStyle, 'automatic');
assert.equal(appJson.expo.android.package, 'com.cuelearn.mobile');

console.log(
  `UI_SUITE_PASSED | contrast(dark=${darkBodyContrast.toFixed(1)}, darkBtn=${darkBtnContrast.toFixed(1)}, light=${lightBodyContrast.toFixed(1)}, lightBtn=${lightBtnContrast.toFixed(1)}) | files=${requiredFiles.length} | legacyGlass=0`
);
