//! Paylasilan istek / yanit modelleri (Python FastAPI tarafiyla eszamanli).

use serde::{Deserialize, Serialize};
use uuid::Uuid;

// ---------------------------------------------------------------------------
// Chat
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct ChatRequest {
    pub message: String,
    #[serde(default)]
    pub agent_name: Option<String>,
    #[serde(default)]
    pub session_id: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct ChatResponse {
    pub reply: String,
    pub agent_used: String,
    pub session_id: String,
}

#[derive(Debug, Serialize, Clone)]
pub struct SessionInfo {
    pub id: String,
    pub title: String,
    pub agent_name: String,
    pub created_at: String,
    pub updated_at: String,
    pub message_count: i64,
}

#[derive(Debug, Deserialize)]
pub struct SessionTitleRequest {
    pub title: String,
}

#[derive(Debug, Serialize)]
pub struct Message {
    pub id: String,
    pub session_id: String,
    pub role: String,
    pub content: String,
    pub agent_name: String,
    pub created_at: String,
    pub reactions: serde_json::Value,
    pub pinned: bool,
    pub starred: bool,
}

#[derive(Debug, Deserialize)]
pub struct SearchChatRequest {
    #[serde(default)]
    pub q: Option<String>,
    #[serde(default)]
    pub session_id: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct BroadcastRequest {
    pub session_id: String,
    pub message: String,
    pub agent_name: Option<String>,
}

// ---------------------------------------------------------------------------
// Agents
// ---------------------------------------------------------------------------

#[derive(Debug, Serialize, Clone)]
pub struct AgentInfo {
    pub id: String,
    pub name: String,
    pub role: String,
    pub system_prompt: String,
    pub provider: String,
    pub model: String,
    pub configured: bool,
}

#[derive(Debug, Deserialize)]
pub struct CustomAgentRequest {
    pub name: String,
    pub role: String,
    pub system_prompt: String,
    #[serde(default)]
    pub provider: Option<String>,
    #[serde(default)]
    pub model: Option<String>,
}

// ---------------------------------------------------------------------------
// Browser (mock)
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct BrowserLaunchRequest {
    #[serde(default = "default_true")]
    pub headless: bool,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Deserialize)]
pub struct BrowserGotoRequest {
    pub session_id: String,
    pub url: String,
}

#[derive(Debug, Deserialize)]
pub struct BrowserClickRequest {
    pub session_id: String,
    pub selector: String,
}

#[derive(Debug, Deserialize)]
pub struct BrowserTypeRequest {
    pub session_id: String,
    pub text: String,
    #[serde(default = "default_true")]
    pub press_enter: bool,
}

#[derive(Debug, Deserialize)]
pub struct BrowserPressRequest {
    pub session_id: String,
    pub key: String,
}

#[derive(Debug, Deserialize)]
pub struct BrowserScreenshotRequest {
    pub session_id: String,
}

#[derive(Debug, Deserialize)]
pub struct BrowserEvalRequest {
    pub session_id: String,
    pub script: String,
}

#[derive(Debug, Deserialize)]
pub struct BrowserNavigateRequest {
    pub session_id: String,
    pub url: String,
}

// ---------------------------------------------------------------------------
// System
// ---------------------------------------------------------------------------

#[derive(Debug, Serialize)]
pub struct HealthResponse {
    pub status: String,
    pub version: String,
}

#[derive(Debug, Deserialize)]
pub struct SessionArchiveRequest {
    pub archived: bool,
}

#[derive(Debug, Deserialize)]
pub struct SessionFavoriteRequest {
    pub favorite: bool,
}

// ---------------------------------------------------------------------------
// Knowledge Base
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct KBSearchRequest {
    pub q: String,
    #[serde(default)]
    pub category_id: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct KBItemRequest {
    pub category_id: Option<String>,
    pub title: String,
    pub content: String,
    #[serde(default)]
    pub tags: Vec<String>,
}

// ---------------------------------------------------------------------------
// Data Table
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct DataTableCreateRequest {
    pub name: String,
    #[serde(default)]
    pub columns: Vec<String>,
}

// ---------------------------------------------------------------------------
// Project
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct ProjectCreateRequest {
    pub name: String,
    #[serde(default)]
    pub description: String,
}

// ---------------------------------------------------------------------------
// Virtual Computer
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct VirtualComputerCreateRequest {
    pub name: String,
}

#[derive(Debug, Deserialize)]
pub struct VirtualComputerGotoRequest {
    pub computer_id: String,
    pub url: String,
}

#[derive(Debug, Deserialize)]
pub struct VirtualComputerClickRequest {
    pub computer_id: String,
    pub selector: String,
}

#[derive(Debug, Deserialize)]
pub struct VirtualComputerTypeRequest {
    pub computer_id: String,
    pub text: String,
}

#[derive(Debug, Deserialize)]
pub struct VirtualComputerEvaluateRequest {
    pub computer_id: String,
    pub script: String,
}

// ---------------------------------------------------------------------------
// System backup / restore / config
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct SystemRestoreRequest {
    pub data: serde_json::Value,
}

#[derive(Debug, Deserialize)]
pub struct SystemConfigImportRequest {
    pub config: serde_json::Value,
}


// ---------------------------------------------------------------------------
// Templates
// ---------------------------------------------------------------------------

#[derive(Debug, Serialize, Clone)]
pub struct Template {
    pub id: String,
    pub name: String,
    pub session_id: String,
    pub message_count: i64,
    pub created_at: String,
}

#[derive(Debug, Deserialize)]
pub struct TemplateCreateRequest {
    pub name: String,
    pub session_id: String,
}

#[derive(Debug, Deserialize)]
pub struct TemplateLoadRequest {
    pub template_id: String,
}
