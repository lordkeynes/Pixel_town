module.exports = [
  {
    "type": "heading",
    "defaultValue": "Pixel Town"
  },
  {
    "type": "text",
    "defaultValue": "Settings for the Main Street watchface."
  },
  {
    "type": "section",
    "items": [
      { "type": "heading", "defaultValue": "Units" },
      {
        "type": "toggle",
        "messageKey": "TempUnit",
        "label": "Use Fahrenheit",
        "description": "Off shows Celsius.",
        "defaultValue": true
      },
      {
        "type": "select",
        "messageKey": "TimeFormat",
        "label": "Time format",
        "defaultValue": "0",
        "options": [
          { "label": "Follow watch setting", "value": "0" },
          { "label": "12-hour", "value": "1" },
          { "label": "24-hour (military)", "value": "2" }
        ]
      }
    ]
  },
  {
    "type": "section",
    "items": [
      { "type": "heading", "defaultValue": "Location" },
      {
        "type": "toggle",
        "messageKey": "UseGPS",
        "label": "Use phone GPS",
        "description": "Off uses the ZIP code below.",
        "defaultValue": false
      },
      {
        "type": "input",
        "messageKey": "ZipCode",
        "label": "ZIP code",
        "defaultValue": "45423",
        "attributes": {
          "placeholder": "45423",
          "type": "text",
          "maxlength": "5"
        }
      }
    ]
  },
  {
    "type": "section",
    "items": [
      { "type": "heading", "defaultValue": "Display" },
      {
        "type": "toggle",
        "messageKey": "ShowBattery",
        "label": "Show battery",
        "defaultValue": true
      },
      {
        "type": "toggle",
        "messageKey": "ShowSunTimes",
        "label": "Show sunrise / sunset",
        "defaultValue": true
      },
      {
        "type": "toggle",
        "messageKey": "ShowWeather",
        "label": "Show temperature & conditions",
        "defaultValue": true
      },
      {
        "type": "toggle",
        "messageKey": "ShowHolidays",
        "label": "Holiday decorations",
        "description": "Bunting, lights and pumpkins on Main Street around Valentine's, Memorial Day, the Fourth, Labor Day, Halloween, Thanksgiving, Christmas and New Year.",
        "defaultValue": true
      }
    ]
  },
  {
    "type": "submit",
    "defaultValue": "Save Settings"
  }
];
