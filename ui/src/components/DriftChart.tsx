"use client";
import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis, Tooltip } from "recharts";

export function DriftChart({ data }: { data: { name: string; score: number }[] }) {
  const chartData = data.length ? data : [{ name: "router", score: 0.05 }, { name: "input", score: 0.12 }];
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={chartData}>
        <XAxis dataKey="name" stroke="#94a3b8" />
        <YAxis stroke="#94a3b8" />
        <Tooltip contentStyle={{ background: "#1a2332", border: "1px solid #2d3a4f" }} />
        <Bar dataKey="score" fill="#3b82f6" />
      </BarChart>
    </ResponsiveContainer>
  );
}
