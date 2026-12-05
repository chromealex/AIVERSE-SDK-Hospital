import React from 'react'
export const StudioButton = ({className,...p}) => <button className={className} {...p} />
export const StudioInput = (p) => <input {...p} />
export const StudioSelect = (p) => <select {...p} />
export const createPanelInput = () => ({ attach: () => () => {}, cancel() {} })
export const createPanelVoice = () => ({ grammar: async () => ({}), start() {}, stop() {}, cancel() {} })
