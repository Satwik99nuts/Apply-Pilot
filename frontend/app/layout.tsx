import "@fontsource-variable/inter";
import "./globals.css";
export const metadata = {
  title: "ApplyPilot · Career workspace",
  description: "Your private job discovery and application tracker.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
