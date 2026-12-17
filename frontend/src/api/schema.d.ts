// Type aliases backed by openapi-typescript output (regenerate via `npm run gen:api`)
import type { components } from "./openapi.gen";

type Schemas = components["schemas"];

export type AuthStatusResponse = Schemas["AuthStatusResponse"];
export type AuthUserResponse = Schemas["AuthUserResponse"];
export type StatsSummaryResponse = Schemas["StatsSummaryResponse"];
export type TimeseriesPoint = Schemas["TimeseriesPoint"];
export type TopItem = Schemas["TopItem"];
export type QueryLogItem = Schemas["QueryLogItem"];
export type LogsPageResponse = Schemas["LogsPageResponse"];
export type RuleItem = Schemas["RuleItem"];
export type TestRuleResponse = Schemas["TestRuleResponse"];
export type BlocklistItem = Schemas["BlocklistItem"];
export type SyncListsResponse = Schemas["SyncListsResponse"];
export type ClientProfileItem = Schemas["ClientProfileItem"];
export type DevicePolicy = Schemas["DevicePolicyModel"];
export type DeviceItem = Schemas["DeviceItem"];
export type CategoryItem = Schemas["CategoryItem"];
export type ThreatItem = Schemas["ThreatItem"];
export type SettingsResponse = Schemas["SettingsResponse"];
export type PauseStatusResponse = Schemas["PauseStatusResponse"];
export type ParsedHeaderInfo = Schemas["ParsedHeaderInfo"];
export type AnswerRecordInfo = Schemas["AnswerRecordInfo"];
export type DiagnosticsQueryResponse = Schemas["DiagnosticsQueryResponse"];
