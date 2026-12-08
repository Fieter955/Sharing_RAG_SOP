"use client";

import { useEffect, useState } from "react";
import { FileText, Layers, Loader2, Search } from "lucide-react";

const STEPS = [
  {
    id: 0,
    label: "Memahami pertanyaan dan membentuk vektor pencarian",
    icon: Search,
  },
  {
    id: 1,
    label: "Mengambil 3 chunk sub judul paling relevan dari Qdrant",
    icon: Layers,
  },
  {
    id: 2,
    label: "Menyusun jawaban terverifikasi berbasis referensi",
    icon: FileText,
  },
];

export function RagProgressSteps() {
  const [activeStep, setActiveStep] = useState(0);

  useEffect(() => {
    const stepOneTimer = setTimeout(() => setActiveStep(1), 850);
    const stepTwoTimer = setTimeout(() => setActiveStep(2), 2000);
    return () => {
      clearTimeout(stepOneTimer);
      clearTimeout(stepTwoTimer);
    };
  }, []);

  return (
    <div className="rounded-2xl border border-zinc-200/80 bg-zinc-50/70 p-4 shadow-2xs">
      <div className="space-y-2">
        {STEPS.map((step) => {
          const Icon = step.icon;
          const isActive = activeStep === step.id;
          const isCompleted = activeStep > step.id;

          return (
            <div
              key={step.id}
              className={`flex items-center gap-3 rounded-xl border px-3 py-2 text-xs transition-all duration-300 ${
                isActive
                  ? "border-blue-200/80 bg-blue-50/70 font-medium text-blue-950"
                  : isCompleted
                    ? "border-zinc-200/60 bg-white/80 text-zinc-600"
                    : "border-transparent bg-transparent text-zinc-400"
              }`}
            >
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border ${
                  isActive
                    ? "border-blue-200 bg-white text-blue-600"
                    : isCompleted
                      ? "border-blue-100 bg-blue-50/70 text-blue-600"
                      : "border-zinc-200/70 bg-white text-zinc-400"
                }`}
              >
                {isActive ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Icon className="h-3.5 w-3.5" />
                )}
              </span>
              <span className="leading-snug">{step.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
