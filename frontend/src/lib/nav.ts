import {
  Bot,
  BookOpen,
  Boxes,
  Building2,
  CircleDollarSign,
  ClipboardList,
  Coins,
  Contact,
  FileText,
  FolderTree,
  Gauge,
  Inbox,
  LayoutDashboard,
  LayoutTemplate,
  Megaphone,
  Receipt,
  Settings,
  Sparkles,
  TrendingUp,
  UserCog,
  Users,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import type { Dictionary } from "@/lib/i18n";

type NavKey = keyof Dictionary["nav"];

export type NavItem = { href: string; label: (t: Dictionary) => string; icon: LucideIcon };
export type NavSection = { title?: (t: Dictionary) => string; items: NavItem[] };

const n = (key: NavKey) => (t: Dictionary) => t.nav[key];

/** Super admin, outside any business. */
export const PLATFORM_NAV: NavSection[] = [
  {
    title: (t) => t.saas.platform,
    items: [
      { href: "/admin", label: (t) => t.saas.overview, icon: Gauge },
      { href: "/admin/businesses", label: (t) => t.saas.businesses, icon: Building2 },
      { href: "/admin/accounts", label: (t) => t.saas.accounts, icon: UserCog },
      { href: "/admin/plans", label: (t) => t.sub.adminTitle, icon: Sparkles },
      { href: "/admin/revenue", label: (t) => t.admin.revenueTitle, icon: CircleDollarSign },
    ],
  },
  { items: [{ href: "/account", label: (t) => t.biz.myAccount, icon: Settings }] },
];

/** Inside a business (its own team, or a super admin who opened it). */
export const BUSINESS_NAV: NavSection[] = [
  { items: [{ href: "/dashboard", label: n("dashboard"), icon: LayoutDashboard }] },
  {
    title: n("commerce"),
    items: [
      { href: "/parties", label: n("parties"), icon: Users },
      { href: "/contacts", label: n("contacts"), icon: Contact },
      { href: "/items", label: n("items"), icon: Boxes },
      { href: "/categories", label: n("categories"), icon: FolderTree },
      { href: "/sale-invoices", label: n("saleInvoices"), icon: Receipt },
      { href: "/purchase-bills", label: n("purchaseBills"), icon: FileText },
    ],
  },
  {
    title: n("whatsapp"),
    items: [
      { href: "/inbox", label: n("inbox"), icon: Inbox },
      { href: "/agents", label: n("agents"), icon: Bot },
      { href: "/knowledge", label: n("knowledge"), icon: BookOpen },
    ],
  },
  {
    title: n("marketing"),
    items: [
      { href: "/campaigns", label: n("campaigns"), icon: Megaphone },
      { href: "/templates", label: n("templates"), icon: LayoutTemplate },
    ],
  },
  {
    title: n("reports"),
    items: [
      { href: "/campaign-reports", label: n("campaignReports"), icon: ClipboardList },
      { href: "/sales-reports", label: n("salesReports"), icon: TrendingUp },
    ],
  },
  {
    title: (t) => t.saas.businessSection,
    items: [
      { href: "/team", label: (t) => t.saas.team, icon: UsersRound },
      { href: "/billing", label: (t) => t.saas.billing, icon: Coins },
      { href: "/settings", label: n("settings"), icon: Settings },
    ],
  },
];
