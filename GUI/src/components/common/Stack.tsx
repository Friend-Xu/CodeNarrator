/** GUI Refactor Step 1：Stack workaround（从 App.tsx 提取——MUI v9 类型
 * 不允许 sx 字符串布局值，此包装层承接 justifyContent 等字符串 props）。 */

import { Stack as MuiStack } from '@mui/material'

type LayoutValue = string | { xs?: string; sm?: string; md?: string; lg?: string; xl?: string }
type StackProps = Omit<React.ComponentProps<typeof MuiStack>, 'sx'> & {
  justifyContent?: LayoutValue; alignItems?: LayoutValue; flexWrap?: LayoutValue; sx?: object
}
export function Stack({ justifyContent, alignItems, flexWrap, sx, ...props }: StackProps) {
  return <MuiStack {...props} sx={{ ...(sx ?? {}), ...(justifyContent ? { justifyContent } : {}), ...(alignItems ? { alignItems } : {}), ...(flexWrap ? { flexWrap } : {}) }} />
}
