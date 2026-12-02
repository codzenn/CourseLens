"use client"

import { Surface } from "@webprodigies/flute"

import {
  CourseChatTourPanel,
  CourseLensIntroPanel,
  TranscriptIndexingTourPanel,
  TranscriptUploadTourPanel,
} from "@/components/courselens-tour-panels"

const STAGE_Y = 220

export default function CourseLensHero() {
  return (
    <>
      <Surface
        id="tour-intro"
        transform={{ x: 0, y: STAGE_Y }}
        style={{ position: "absolute", left: 0, top: 0, width: 1120 }}
      >
        <CourseLensIntroPanel />
      </Surface>
      <Surface
        id="tour-upload"
        transform={{ x: -390, y: -35, z: -1200 }}
        style={{ position: "absolute", left: 0, top: 0, width: 1120 }}
      >
        <TranscriptUploadTourPanel />
      </Surface>
      <Surface
        id="tour-indexing"
        transform={{ x: -780, y: -291, z: -2400 }}
        style={{ position: "absolute", left: 0, top: 0, width: 1120 }}
      >
        <TranscriptIndexingTourPanel />
      </Surface>
      <Surface
        id="tour-chat"
        transform={{ x: -1170, y: -547, z: -3600 }}
        style={{ position: "absolute", left: 0, top: 0, width: 1120 }}
      >
        <CourseChatTourPanel />
      </Surface>
    </>
  )
}
