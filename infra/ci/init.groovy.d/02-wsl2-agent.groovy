import hudson.model.Node
import hudson.slaves.DumbSlave
import hudson.slaves.JNLPLauncher
import hudson.slaves.RetentionStrategy
import jenkins.model.Jenkins

def j = Jenkins.get()
def agentName = "wsl2-qa-agent"
def remoteFs = "/home/tanc/.local/share/lexvault-ci/workspace"

def existing = j.getNode(agentName)
if (existing == null) {
    def launcher = new JNLPLauncher(true) // WebSocket transport (no port 50000!)
    def node = new DumbSlave(
        agentName,
        remoteFs,
        launcher
    )
    node.setNodeDescription("WSL2 Native QA & Deploy Inbound Agent (WebSocket, 1 serial executor, zero docker.sock)")
    node.setNumExecutors(1)
    node.setMode(Node.Mode.NORMAL)
    node.setLabelString("wsl2-qa linux")
    node.setRetentionStrategy(new RetentionStrategy.Always())
    j.addNode(node)
    j.save()
    println("[LexVault-CI] Created permanent WebSocket agent '${agentName}'.")
}

def computer = j.getComputer(agentName)
if (computer != null) {
    def secret = computer.getJnlpMac()
    def secretFile = new File("/var/jenkins_home/.wsl2_agent_secret")
    secretFile.text = secret + "\n"
    secretFile.setReadable(false, false)
    secretFile.setReadable(true, true)
    println("[LexVault-CI] Exported agent secret to /var/jenkins_home/.wsl2_agent_secret.")
}
