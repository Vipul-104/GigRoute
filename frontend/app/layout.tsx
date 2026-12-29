import "./style.css";
export const metadata = {
  title: "GigRoute | Pune",
  description: "Plan delivery shifts and warehouse staffing across Pune.",
  icons: { icon: "/brand.svg" },
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
