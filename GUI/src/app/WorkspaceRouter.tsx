/** GUI Refactor Step 2.2：WorkspaceRouter——Area 切换（navigateArea transition
 * contract 驱动）+ 渲染当前 Area。Step 2.4 阶段：Workbench 真实投影，
 * 其余 Area 为 placeholder（业务迁移 Step 3+）。 */

import { useWorkspace } from './WorkspaceContext'
import { WorkbenchView } from '../areas/Workbench/WorkbenchView'
import { NarrativeIntentView } from '../areas/NarrativeIntent/NarrativeIntentView'
import { SceneDecisionView } from '../areas/SceneDecision/SceneDecisionView'
import { MutationView } from '../areas/MutationHandling/MutationView'
import { ProductionView } from '../areas/ProductionRuntime/ProductionView'

export function WorkspaceRouter() {
  const { currentArea } = useWorkspace()
  switch (currentArea) {
    case 'workbench': return <WorkbenchView />
    case 'narrative': return <NarrativeIntentView />
    case 'scene': return <SceneDecisionView />
    case 'mutation': return <MutationView />
    case 'production': return <ProductionView />
  }
}
