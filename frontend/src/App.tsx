import React from 'react'
import { useSelector } from 'react-redux'
import { RootState } from './store/index.ts'
import { Header } from './components/Header.tsx'
import { CaseList } from './components/CaseList.tsx'
import { CaseWorkspace } from './components/CaseWorkspace.tsx'
import { CreateCaseModal } from './components/CreateCaseModal.tsx'

export const App: React.FC = () => {
  const selectedCaseId = useSelector((state: RootState) => state.caseUi.selectedCaseId)
  const isCreatingCase = useSelector((state: RootState) => state.caseUi.isCreatingCase)

  return (
    <>
      {selectedCaseId ? (
        <CaseWorkspace />
      ) : (
        <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
          <Header />
          <main style={{ flex: 1 }}>
            <CaseList />
          </main>
        </div>
      )}
      {isCreatingCase && <CreateCaseModal />}
    </>
  )
}

export default App
