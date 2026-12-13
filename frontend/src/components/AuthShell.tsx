import type { ReactNode } from "react";

import Icon, { type IconName } from "./Icon";
import { Logo } from "./Layout";

const HIGHLIGHTS: { icon: IconName; title: string; text: string }[] = [
  { icon: "bolt", title: "Book in seconds", text: "Pick your seats and you're in, no queues." },
  { icon: "shield", title: "Never oversold", text: "Every seat is reserved the moment you book." },
  { icon: "calendar", title: "All in one place", text: "Your tickets and cancellations, always in sync." },
];

/** Full-screen split layout for the login and register pages. */
export default function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-zinc-950 p-12 text-white lg:flex lg:flex-col">
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-[radial-gradient(60%_50%_at_20%_10%,rgb(99_102_241/0.55),transparent),radial-gradient(50%_45%_at_90%_80%,rgb(217_70_239/0.4),transparent)]"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-[linear-gradient(rgb(255_255_255/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(255_255_255/0.04)_1px,transparent_1px)] bg-[size:44px_44px]"
        />
        <div className="relative flex items-center gap-2.5">
          <span className="grid size-9 place-items-center rounded-xl bg-white/10 ring-1 ring-white/20 backdrop-blur">
            <Icon name="ticket" className="size-5" />
          </span>
          <span className="text-base font-extrabold tracking-tight">Event Booking</span>
        </div>

        <div className="relative mt-auto max-w-md">
          <p className="badge bg-white/10 text-indigo-100 ring-1 ring-white/15">
            <Icon name="sparkles" className="size-3.5" />
            Concerts · Theatre · Sports · Conferences
          </p>
          <p className="mt-6 text-4xl leading-tight font-extrabold tracking-tight xl:text-5xl">
            Your next great night out starts here.
          </p>
          <ul className="mt-10 space-y-5">
            {HIGHLIGHTS.map((item) => (
              <li key={item.title} className="flex gap-4">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/10 ring-1 ring-white/15">
                  <Icon name={item.icon} className="size-5 text-indigo-200" />
                </span>
                <span>
                  <span className="block font-semibold">{item.title}</span>
                  <span className="block text-sm text-zinc-400">{item.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <main className="flex flex-col px-6 py-10 sm:px-12">
        <div className="lg:hidden">
          <Logo />
        </div>
        <div className="mx-auto my-auto w-full max-w-sm py-10">
          <h1 className="text-3xl font-extrabold tracking-tight text-zinc-900">{title}</h1>
          <p className="mt-2 text-sm text-zinc-500">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <p className="mt-8 text-center text-sm text-zinc-500">{footer}</p>
        </div>
      </main>
    </div>
  );
}
