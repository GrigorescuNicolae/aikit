export type AsciiTheme = { fg: string; border: string; line: string; arrow: string; corner?: string }
export type AsciiRenderOptions = {
  useAscii?: boolean
  paddingX?: number
  paddingY?: number
  boxBorderPadding?: number
  colorMode?: 'none' | 'auto' | 'ansi16' | 'ansi256' | 'truecolor' | 'html'
  theme?: Partial<AsciiTheme>
}
export declare function renderMermaidASCII(text: string, options?: AsciiRenderOptions): string
