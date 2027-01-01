import {createContext,useContext} from 'react'

export type VoiceEntry={
 text?:string
 role?:string
 shots?:string[]
 batch?:boolean
}
export const StudioVoice=createContext<((entry:VoiceEntry)=>void)|null>(null)
export const useStudioVoice=()=>useContext(StudioVoice)
