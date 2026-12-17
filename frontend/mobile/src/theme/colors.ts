/**
 * Apple iOS 26 亮色模式 + Liquid Glass 语义色板（严格参照 Apple Human Interface Guidelines）。
 * 所有色彩采用语义化 Token，强调明净通透的浅色画布、克制的系统强调色与玻璃镜面高光层次。
 */
export const COLORS = {
  /** iOS systemGroupedBackground 亮色基底 */
  canvasBase: '#F2F2F7',
  /** 顶部柔光天蓝氛围渐变 */
  canvasSky: '#E6F2FF',
  /** 中部极淡薰衣草折射光斑 */
  canvasLavender: '#EFEBFF',
  /** 底部清透冰蓝光斑 */
  canvasAqua: '#E1F6FF',

  /** iOS 26 亮色 systemBlue 主交互强调色 */
  systemBlue: '#0088FF',
  systemBlueDeep: '#0066E6',
  systemBlueGlass: 'rgba(0, 136, 255, 0.13)',
  systemBlueBorder: 'rgba(0, 136, 255, 0.28)',

  /** iOS 系统辅助色：靛蓝与天青 */
  systemIndigo: '#5856D6',
  systemCyan: '#32ADE6',

  /** iOS systemGreen（低风险 / 掌握稳固 / 记得） */
  systemGreen: '#34C759',
  systemGreenText: '#1D8F3C',
  systemGreenGlass: 'rgba(52, 199, 89, 0.14)',
  systemGreenBorder: 'rgba(52, 199, 89, 0.32)',

  /** iOS systemOrange（高风险提示 / 模糊） */
  systemOrange: '#FF9500',
  systemOrangeText: '#B86200',
  systemOrangeGlass: 'rgba(255, 149, 0, 0.14)',
  systemOrangeBorder: 'rgba(255, 149, 0, 0.34)',

  /** iOS systemRed（首答错误 / 忘记 / 退出） */
  systemRed: '#FF3B30',
  systemRedText: '#CC261D',
  systemRedGlass: 'rgba(255, 59, 48, 0.13)',
  systemRedBorder: 'rgba(255, 59, 48, 0.30)',

  /** iOS 亮色文本层级（HIG Label Colors） */
  labelPrimary: '#1C1C1E',
  labelSecondary: 'rgba(60, 60, 67, 0.68)',
  labelTertiary: 'rgba(60, 60, 67, 0.44)',

  /** Liquid Glass 材质与高光描边 */
  glassFillStrong: 'rgba(255, 255, 255, 0.84)',
  glassFillRegular: 'rgba(255, 255, 255, 0.66)',
  glassFillClear: 'rgba(255, 255, 255, 0.44)',
  glassInputFill: 'rgba(255, 255, 255, 0.72)',
  glassSpecularTop: 'rgba(255, 255, 255, 0.96)',
  glassBorder: 'rgba(255, 255, 255, 0.80)',
  glassOuterHairline: 'rgba(15, 23, 42, 0.07)',
  separator: 'rgba(60, 60, 67, 0.12)',

  /** 纯白与浮层阴影色 */
  white: '#FFFFFF',
  shadow: '#1D3557',
} as const;

/** iOS 26 Concentric Squircle 统一圆角尺度。 */
export const RADIUS = {
  card: 26,
  cardInner: 18,
  input: 16,
  pill: 999,
} as const;
