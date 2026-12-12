import { configureStore } from '@reduxjs/toolkit'
import { rcaApi } from './api.ts'
import caseReducer from './caseSlice.ts'

export const store = configureStore({
  reducer: {
    [rcaApi.reducerPath]: rcaApi.reducer,
    caseUi: caseReducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware().concat(rcaApi.middleware),
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
