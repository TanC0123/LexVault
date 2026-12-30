import hudson.model.*
import hudson.security.*
import hudson.slaves.*
import hudson.tools.*
import jenkins.model.*
import org.allurereport.jenkins.tools.AllureCommandlineInstallation

def j = Jenkins.get()

// 1. Configure local admin user (idempotent)
def adminUser = System.getenv("JENKINS_ADMIN_USER") ?: "lexvault-admin"
def adminPass = System.getenv("JENKINS_ADMIN_PASS") ?: "LexVaultCI@2026"

if (!(j.getSecurityRealm() instanceof HudsonPrivateSecurityRealm)) {
    def realm = new HudsonPrivateSecurityRealm(false)
    realm.createAccount(adminUser, adminPass)
    j.setSecurityRealm(realm)

    def strategy = new FullControlOnceLoggedInAuthorizationStrategy()
    strategy.setAllowAnonymousRead(false)
    j.setAuthorizationStrategy(strategy)
} else {
    def realm = (HudsonPrivateSecurityRealm) j.getSecurityRealm()
    if (realm.getUser(adminUser) == null) {
        realm.createAccount(adminUser, adminPass)
    }
}

// 2. Root URL & controller executor hygiene (0 executors on controller; all builds run on WSL2 agent)
def jlc = JenkinsLocationConfiguration.get()
jlc.setUrl("http://127.0.0.1:18090/")
jlc.setAdminAddress("qa@lexvault.local")
jlc.save()

j.setNumExecutors(0)
j.setMode(Node.Mode.EXCLUSIVE)

// 3. Configure pre-installed offline Allure CLI on WSL2 agent (zero runtime download)
def allureDesc = j.getDescriptorByType(AllureCommandlineInstallation.DescriptorImpl.class)
if (allureDesc != null) {
    def desiredHome = "/home/tanc/.local/allure-2.32.2"
    def existing = allureDesc.getInstallations().find { it.getName() == "allure-2.32.2" }
    if (existing == null || existing.getHome() != desiredHome) {
        def inst = new AllureCommandlineInstallation("allure-2.32.2", desiredHome, [])
        allureDesc.setInstallations(inst)
        allureDesc.save()
    }
}

// 4. Global NO_PROXY environment variables
def globalNodeProps = j.getGlobalNodeProperties()
def envPropsList = globalNodeProps.getAll(EnvironmentVariablesNodeProperty.class)
def envVars = envPropsList.isEmpty()
    ? new EnvironmentVariablesNodeProperty().getEnvVars()
    : envPropsList.get(0).getEnvVars()
if (envPropsList.isEmpty()) {
    def prop = new EnvironmentVariablesNodeProperty()
    globalNodeProps.add(prop)
    envVars = prop.getEnvVars()
}
envVars.put("NO_PROXY", "127.0.0.1,localhost,::1,gitea,jenkins")
envVars.put("no_proxy", "127.0.0.1,localhost,::1,gitea,jenkins")

j.save()
println("[LexVault-CI] 01-base-config initialized (admin=${adminUser}, controller executors=0, allure-2.32.2 offline configured).")
