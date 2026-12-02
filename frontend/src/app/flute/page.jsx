import React from "react";
import { notFound } from "next/navigation";
import FluteStudio from "../../../src/flute/Studio";
export default function FlutePage() {
  if (process.env.NODE_ENV !== "development") notFound();
  return <><meta name="flute-project" content="6a7717fd-a6e5-4902-b7ce-a3d13b5c6e71" /><FluteStudio /></>;
}
