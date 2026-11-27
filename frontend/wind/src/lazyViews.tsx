import { createElement, lazy, type ComponentProps, type ComponentType } from 'react';
import { retryable } from './retryLoader.mjs';

/**
 * Route-level code splitting. Each view is its own chunk, so the shell, sign-in and Overview load
 * without the builders (Apollo canvas), Data Setup, Calendar and so on. `preload` lets navigation
 * start the download on hover/focus/idle (intent-based preloading) before the user commits.
 * A failed download is retryable: `resetLazyViews()` recreates the React.lazy instances (React itself
 * caches a rejected lazy forever), and the error boundary around the views calls it from "Try again".
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyComponent = ComponentType<any>;
export type LazyView<C extends AnyComponent> = ComponentType<ComponentProps<C>> & { preload: () => Promise<unknown> };

const resetters: Array<() => void> = [];
export const resetLazyViews = () => resetters.forEach(reset => reset());

export function lazyWithPreload<C extends AnyComponent>(loader: () => Promise<{ default: C }>): LazyView<C> {
  const load = retryable(loader);
  let Inner = lazy(load) as AnyComponent;
  resetters.push(() => { Inner = lazy(load) as AnyComponent; });
  const View = ((props: ComponentProps<C>) => createElement(Inner, props)) as LazyView<C>;
  View.preload = load;
  return View;
}

export const Operations = lazyWithPreload(() => import('./Operations').then(m => ({ default: m.Operations })));
export const ProcessStudio = lazyWithPreload(() => import('./ProcessStudio').then(m => ({ default: m.ProcessStudio })));
export const WorkflowStudio = lazyWithPreload(() => import('./WorkflowStudio').then(m => ({ default: m.WorkflowStudio })));
export const FormStudio = lazyWithPreload(() => import('./FormStudio').then(m => ({ default: m.FormStudio })));
export const TeamStudio = lazyWithPreload(() => import('./TeamStudio').then(m => ({ default: m.TeamStudio })));
export const WorkItems = lazyWithPreload(() => import('./WorkItems').then(m => ({ default: m.WorkItems })));
export const TaskDetails = lazyWithPreload(() => import('./TaskDetails').then(m => ({ default: m.TaskDetails })));
export const TaskBoard = lazyWithPreload(() => import('./TaskBoard').then(m => ({ default: m.TaskBoard })));
export const MyDay = lazyWithPreload(() => import('./MyDay').then(m => ({ default: m.MyDay })));
export const CalendarView = lazyWithPreload(() => import('./CalendarView').then(m => ({ default: m.CalendarView })));
export const Insights = lazyWithPreload(() => import('./Insights').then(m => ({ default: m.Insights })));
export const ActivityView = lazyWithPreload(() => import('./ActivityView').then(m => ({ default: m.ActivityView })));
export const DataSetup = lazyWithPreload(() => import('./DataSetup').then(m => ({ default: m.DataSetup })));
export const AdminIntegrations = lazyWithPreload(() => import('./AdminIntegrations').then(m => ({ default: m.AdminIntegrations })));
export const CustomPages = lazyWithPreload(() => import('./CustomPages').then(m => ({ default: m.CustomPages })));
export const WorkspaceSettings = lazyWithPreload(() => import('./WorkspaceSupport').then(m => ({ default: m.WorkspaceSettings })));
export const HelpDocumentation = lazyWithPreload(() => import('./WorkspaceSupport').then(m => ({ default: m.HelpDocumentation })));

/** Which chunks a navigation target needs; used to preload on intent and when the browser is idle. */
export const navPreloaders: Record<string, Array<() => Promise<unknown>>> = {
  mine: [], home: [],
  day: [MyDay.preload], tasks: [TaskDetails.preload], board: [TaskBoard.preload, TaskDetails.preload],
  calendar: [CalendarView.preload], 'work-items': [WorkItems.preload], team: [TeamStudio.preload],
  insights: [Insights.preload], activity: [ActivityView.preload], pages: [CustomPages.preload],
  settings: [WorkspaceSettings.preload], help: [HelpDocumentation.preload],
  processes: [Operations.preload], forms: [Operations.preload],
  admin: [ProcessStudio.preload, FormStudio.preload, WorkflowStudio.preload, TeamStudio.preload,
    DataSetup.preload, AdminIntegrations.preload],
};
