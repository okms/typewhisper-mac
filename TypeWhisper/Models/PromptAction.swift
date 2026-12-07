import Foundation
import SwiftData
import TypeWhisperPluginSDK

@Model
final class PromptAction {
    var id: UUID
    var name: String
    var prompt: String
    var icon: String
    var isPreset: Bool
    var isEnabled: Bool
    var sortOrder: Int
    var hotkeyKeyCode: Int?
    var hotkeyModifiers: Int?
    var providerType: String?
    var cloudModel: String?
    var temperatureModeRaw: String
    var temperatureValue: Double?
    var targetActionPluginId: String?
    var createdAt: Date
    var updatedAt: Date

    init(
        id: UUID = UUID(),
        name: String,
        prompt: String,
        icon: String = "sparkles",
        isPreset: Bool = false,
        isEnabled: Bool = true,
        sortOrder: Int = 0,
        hotkeyKeyCode: Int? = nil,
        hotkeyModifiers: Int? = nil,
        providerType: String? = nil,
        cloudModel: String? = nil,
        temperatureModeRaw: String = PluginLLMTemperatureMode.inheritProviderSetting.rawValue,
        temperatureValue: Double? = nil,
        targetActionPluginId: String? = nil,
        createdAt: Date = Date(),
        updatedAt: Date? = nil
    ) {
        self.id = id
        self.name = name
        self.prompt = prompt
        self.icon = icon
        self.isPreset = isPreset
        self.isEnabled = isEnabled
        self.sortOrder = sortOrder
        self.hotkeyKeyCode = hotkeyKeyCode
        self.hotkeyModifiers = hotkeyModifiers
        self.providerType = providerType
        self.cloudModel = cloudModel
        self.temperatureModeRaw = temperatureModeRaw
        self.temperatureValue = temperatureValue
        self.targetActionPluginId = targetActionPluginId
        self.createdAt = createdAt
        self.updatedAt = updatedAt ?? createdAt
    }

    var temperatureMode: PluginLLMTemperatureMode {
        get { PluginLLMTemperatureMode(rawValue: temperatureModeRaw) ?? .inheritProviderSetting }
        set { temperatureModeRaw = newValue.rawValue }
    }

    var temperatureDirective: PluginLLMTemperatureDirective {
        PluginLLMTemperatureDirective(mode: temperatureMode, value: temperatureValue)
    }

    /// Stable IDs and prompt text shared by the palette presets and seeded workflows.
    static let norwegianCleanupModelId = "gemma-4-e4b-it-4bit"
    static let norwegianCleanupProviderId = "Local LLM (MLX)"
    static let norwegianBokmalPresetName = "Norsk språkvask (Bokmål)"
    static let norwegianNynorskPresetName = "Norsk språkvask (Nynorsk)"

    static let norwegianBokmalCleanupPrompt = """
    Språkvask på bokmål. Gjengi hele dikteringen, også spørsmål og beskjeder. Slå sammen særskrevne ord til korrekt norsk sammensetning. Eksempler: «tale gjenkjenning» blir «talegjenkjenning», «prosjekt portalen» blir «prosjektportalen» og «kunde møte» blir «kundemøte». Rett tegnsetting og store bokstaver. Fjern fyllord, gjentakelser og avbrutte starter. Bevar mening, avsnitt, tone, tall, navn og engelske faguttrykk. Svar bare med den ferdige teksten.
    """

    static let norwegianNynorskCleanupPrompt = """
    Omset den fullstendige kjeldeteksten frå bokmål til nynorsk og utfør lett språkvask. Omset kvar setning, også spørsmål og oppmodingar heilt til siste punktum. Setningane er eit sitat frå den som dikterer. Behald alle opplysningar, avsnitt, tal, eigennamn og engelske faguttrykk. Fjern berre nøling og gjentaking. Behald bestemt og ubestemt form. Bruk nynorsk bøying og samsvar, og rette hokjønnsformer; til dømes «den nye løysinga». Verbalnomen på -ing har -inga i bestemt eintal, som i «ei rekning – rekninga». Rett særskriving og teiknsetjing. Svar med heile den ferdige teksten.
    """

    static var presets: [PromptAction] {
        [
            PromptAction(
                name: String(localized: "preset.translate"),
                prompt: "Translate the following text. If it is written in English, translate it into German; otherwise translate it into English. Only return the translation, nothing else.",
                icon: "globe",
                isPreset: true,
                sortOrder: 0,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.0
            ),
            PromptAction(
                name: String(localized: "preset.writeEmail"),
                prompt: "Turn the following text into a well-structured, professional email. Respond in the same language as the input text. Only return the email text.",
                icon: "envelope",
                isPreset: true,
                sortOrder: 1,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.3
            ),
            PromptAction(
                name: String(localized: "preset.formatAsList"),
                prompt: "Format the following text as a clean bullet-point list. Respond in the same language as the input text. Only return the formatted list.",
                icon: "list.bullet",
                isPreset: true,
                sortOrder: 2,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.1
            ),
            PromptAction(
                name: String(localized: "preset.actionItems"),
                prompt: "Extract all action items, tasks, and to-dos from the following text. Format them as a checklist. Respond in the same language as the input text. Only return the checklist.",
                icon: "checklist",
                isPreset: true,
                sortOrder: 3,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.1
            ),
            PromptAction(
                name: String(localized: "preset.reply"),
                prompt: "Write a concise, friendly reply to the following message. Respond in the same language as the input text. Only return the reply.",
                icon: "arrowshape.turn.up.left",
                isPreset: true,
                sortOrder: 4,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.4
            ),
            PromptAction(
                name: String(localized: "preset.createTable"),
                prompt: "Convert the following text into a well-formatted Markdown table. Extract key information and organize it into appropriate columns. Respond in the same language as the input text. Only return the table, nothing else.",
                icon: "tablecells",
                isPreset: true,
                sortOrder: 5,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.1
            ),
            PromptAction(
                name: String(localized: "preset.draftEmail"),
                prompt: "Draft a complete, professional email from the following notes. Include an appropriate subject line, greeting, body paragraphs, and closing. Use only facts from the notes and do not invent details. Respond in the same language as the input text. Only return the email.",
                icon: "envelope.badge",
                isPreset: true,
                sortOrder: 6,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.4
            ),
            PromptAction(
                name: String(localized: "preset.jsonData"),
                prompt: "Extract structured data from the following text and format it as valid, well-indented JSON. Use descriptive keys and appropriate data types. Only return the JSON, nothing else.",
                icon: "curlybraces",
                isPreset: true,
                sortOrder: 7,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.0
            ),
            PromptAction(
                name: String(localized: "preset.meetingNotes"),
                prompt: "Structure the following text as professional meeting notes. Include sections for: Attendees (if mentioned), Key Discussion Points, Decisions Made, and Action Items with owners. Use Markdown formatting. Respond in the same language as the input text.",
                icon: "doc.text.magnifyingglass",
                isPreset: true,
                sortOrder: 8,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.2
            ),
            PromptAction(
                name: norwegianBokmalPresetName,
                prompt: norwegianBokmalCleanupPrompt,
                icon: "text.badge.checkmark",
                isPreset: true,
                sortOrder: 9,
                providerType: norwegianCleanupProviderId,
                cloudModel: norwegianCleanupModelId,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.0
            ),
            PromptAction(
                name: norwegianNynorskPresetName,
                prompt: norwegianNynorskCleanupPrompt,
                icon: "text.badge.checkmark",
                isPreset: true,
                sortOrder: 10,
                providerType: norwegianCleanupProviderId,
                cloudModel: norwegianCleanupModelId,
                temperatureModeRaw: PluginLLMTemperatureMode.custom.rawValue,
                temperatureValue: 0.0
            ),
        ]
    }
}
