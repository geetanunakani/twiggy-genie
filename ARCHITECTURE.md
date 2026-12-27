\# Twiggy Genie — Architecture



\## 1. System Overview



Twiggy Genie is an AI-powered food ordering prototype. Users interact with a web interface using natural language. The Gemini-powered agent interprets requests and invokes MCP tools exposed by the backend.



\## 2. High-Level Architecture



```text

User

&#x20; |

&#x20; v

Web Interface (HTML/CSS/JavaScript)

&#x20; |

&#x20; v

FastAPI Application

&#x20; |

&#x20; +---- Authentication and User Profiles

&#x20; |

&#x20; +---- Chat API

&#x20; |       |

&#x20; |       v

&#x20; |    Gemini AI Agent

&#x20; |       |

&#x20; |       v

&#x20; |    MCP Client

&#x20; |       |

&#x20; |       v

&#x20; |    MCP Server (/mcp)

&#x20; |       |

&#x20; |       v

&#x20; |    Commerce Tools

&#x20; |

&#x20; +---- Cart and Order APIs

&#x20; |

&#x20; v

MongoDB

```



\## 3. Main Components



\- \*\*Frontend:\*\* Collects user preferences, displays recommendations, manages the cart and requests explicit order confirmation.

\- \*\*FastAPI:\*\* Handles HTTP requests, authentication, chat, cart and order operations.

\- \*\*Gemini Agent:\*\* Interprets natural-language requests and coordinates tool calls.

\- \*\*MCP Server:\*\* Exposes restaurant, menu, cart and order operations through Streamable HTTP.

\- \*\*Commerce Services:\*\* Implements catalog search, cart operations, safety checks and order lifecycle logic.

\- \*\*MongoDB:\*\* Stores user, catalog, cart and order data.



\## 4. Order Lifecycle



```text

Restaurant Search

&#x20;      |

&#x20;      v

Menu Discovery

&#x20;      |

&#x20;      v

Add Items to Cart

&#x20;      |

&#x20;      v

View Cart

&#x20;      |

&#x20;      v

Preview Order

&#x20;      |

&#x20;      v

Explicit User Confirmation

&#x20;      |

&#x20;      v

Place Order

&#x20;      |

&#x20;      v

Track or Cancel Order

```



The order placement action requires explicit confirmation through the interface.



\## 5. Safety and Security



\- User authentication and token-based access.

\- Diet and allergen checks.

\- Budget-aware restaurant and menu discovery.

\- Explicit confirmation before order placement.

\- Environment-based configuration for credentials.

\- `.env` excluded from version control.



\## 6. Testing



The local pytest run reported 93 passed and 68 skipped. The browser workflow was manually tested for restaurant discovery, cart operations, preview, order placement, order history, status refresh and cancellation.



\## 7. Prototype Limitations



Orders are simulated and stored in the application database. The prototype does not dispatch real restaurant orders, process payments or provide live delivery tracking.



