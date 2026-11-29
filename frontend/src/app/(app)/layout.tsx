import { AuthProvider } from "@/components/AuthProvider";
import { Header } from "@/components/Header";

/** Every page in this group needs a logged-in user. */
export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <AuthProvider>
      {/* keyboard users: jump past the header (visible once focused) */}
      <a
        href="#main"
        className="sr-only rounded-xl bg-hero px-4 py-2 font-semibold text-hero-ink focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50"
      >
        ข้ามไปเนื้อหา
      </a>
      <Header />
      <main id="main" tabIndex={-1} className="mx-auto max-w-[1400px] px-4 py-8 outline-none sm:px-8 sm:py-12">
        {children}
      </main>
    </AuthProvider>
  );
}
