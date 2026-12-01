from agent_services.serve import main  # Use the agent-owned LangHost startup.
if __name__ == "__main__":  # Support independent local development.
    main()  # Default local agent serving to port 2025.
