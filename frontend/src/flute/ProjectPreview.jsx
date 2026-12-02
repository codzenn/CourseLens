"use client";
import React from "react";
import { ProjectPreview } from "@webprodigies/flute/preview";
import { sceneModules } from "./catalog";
// Host-owned development flag: no process, Vite or Electron globals in this adapter.
export function FluteProjectPreview({ children, enabled, active, ...props }) {
  if (!enabled) return children;
  return <ProjectPreview {...props} projectId="6a7717fd-a6e5-4902-b7ce-a3d13b5c6e71" enabled={enabled} active={active} sceneModules={sceneModules}>{children}</ProjectPreview>;
}
