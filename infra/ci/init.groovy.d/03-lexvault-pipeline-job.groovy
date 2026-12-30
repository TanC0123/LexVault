import hudson.plugins.git.*
import jenkins.model.Jenkins
import org.jenkinsci.plugins.gwt.GenericTrigger
import org.jenkinsci.plugins.gwt.GenericVariable
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob

def j = Jenkins.get()
def jobName = "LexVault-QA-Gate"
def repoUrl = "http://gitea:3000/lexvault/lexvault.git"
def hookToken = System.getenv("JENKINS_WEBHOOK_TOKEN") ?: "lexvault-ci-hook"

def job = j.getItem(jobName)
if (job == null) {
    job = j.createProject(WorkflowJob.class, jobName)
    job.setDescription("LexVault 全栈四维自动化测试与自动回滚质量门禁流水线 (Gitea Webhook -> Staging 全隔离门禁 -> Allure 历史趋势 -> 安全发布/自动回滚)")

    def scm = new GitSCM(
        [new UserRemoteConfig(repoUrl, "origin", "", null)],
        [new BranchSpec("*/main")],
        null,
        null,
        []
    )
    def flowDef = new CpsScmFlowDefinition(scm, "Jenkinsfile")
    flowDef.setLightweight(true)
    job.setDefinition(flowDef)

    // Configure Generic Webhook Trigger for Gitea push events on refs/heads/main
    def refVar = new GenericVariable("PUSH_REF", '$.ref')
    refVar.setExpressionType(org.jenkinsci.plugins.gwt.ExpressionType.JSONPath)
    def commitVar = new GenericVariable("PUSH_COMMIT", '$.after')
    commitVar.setExpressionType(org.jenkinsci.plugins.gwt.ExpressionType.JSONPath)

    def trigger = new GenericTrigger(
        [refVar, commitVar],
        [],
        []
    )
    trigger.setToken(hookToken)
    trigger.setCauseString('Gitea Push on $PUSH_REF ($PUSH_COMMIT)')
    trigger.setRegexpFilterText('$PUSH_REF')
    trigger.setRegexpFilterExpression('^refs/heads/main$')
    trigger.setPrintContributedVariables(true)
    trigger.setPrintPostContent(false)
    trigger.setSilentResponse(false)

    job.addTrigger(trigger)
    job.save()
    println("[LexVault-CI] Created Pipeline job '${jobName}' with Gitea GenericWebhookTrigger.")
} else {
    println("[LexVault-CI] Pipeline job '${jobName}' already exists.")
}
